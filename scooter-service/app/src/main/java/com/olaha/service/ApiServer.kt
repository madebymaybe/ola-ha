package com.olaha.service

import android.util.Log
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.PrintWriter
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.Executors
import org.json.JSONObject

class ApiServer(
    private val state: StateStore,
    private val apiKey: String,
    private val pairingCode: String,
    private val pairingAlreadyUsed: () -> Boolean,
    private val markPairingUsed: () -> Unit,
    private val onReady: () -> Unit,
    private val port: Int = 8765
) {
    private val executor = Executors.newCachedThreadPool()
    @Volatile private var running = false
    private val pairingLock = Any()
    private var failedPairAttempts = 0
    private var pairingBlockedUntil = 0L
    private var server: ServerSocket? = null

    fun start() {
        if (running) return
        running = true
        executor.submit {
            try {
                // Do not depend on Android's IPv4/IPv6 wildcard preference.
                // The scooter LAN and existing wifican service are commonly
                // reached over IPv4.
                server = ServerSocket(
                    port,
                    50,
                    InetAddress.getByName("0.0.0.0")
                )
                Log.i(TAG, "HTTP API listening on 0.0.0.0:$port")
                onReady()
                while (running) {
                    try {
                        val client = server!!.accept()
                        executor.submit { handle(client) }
                    } catch (error: Exception) {
                        if (running) Log.w(TAG, "Accept failed", error)
                    }
                }
            } catch (error: Exception) {
                Log.e(TAG, "Could not bind HTTP API on port $port", error)
            }
        }
    }

    fun stop() {
        running = false
        server?.close()
        executor.shutdownNow()
    }

    private fun handle(socket: Socket) {
        socket.use {
            it.soTimeout = 5000
            val reader = BufferedReader(InputStreamReader(it.getInputStream()))
            val request = reader.readLine() ?: return
            val headers = HashMap<String, String>()
            while (true) {
                val line = reader.readLine() ?: break
                if (line.isEmpty()) break
                line.substringBefore(":").lowercase().let { key ->
                    headers[key] = line.substringAfter(":", "").trim()
                }
            }
            val bodyLength = headers["content-length"]?.toIntOrNull() ?: 0
            val body = if (bodyLength > 0) {
                CharArray(bodyLength).also { reader.read(it, 0, bodyLength) }.concatToString()
            } else {
                ""
            }
            val path = request.split(" ").getOrNull(1)?.substringBefore("?") ?: "/"
            val method = request.split(" ").firstOrNull() ?: "GET"
            val authorized = headers["x-api-key"] == apiKey
            val responseBody: String
            val status: String
            when {
                path == "/api/v1/health" -> {
                    status = "200 OK"
                    responseBody = """{"ok":true,"connected":${state.connected}}"""
                }
                method == "POST" && path == "/api/v1/pair" -> {
                    val supplied = runCatching { JSONObject(body).optString("code") }.getOrNull()
                    val result = synchronized(pairingLock) {
                        val now = System.currentTimeMillis()
                        when {
                            now < pairingBlockedUntil ->
                                "429 Too Many Requests" to """{"detail":"pairing temporarily blocked"}"""
                            !pairingAlreadyUsed() && supplied == pairingCode -> {
                                failedPairAttempts = 0
                                markPairingUsed()
                                "200 OK" to JSONObject().put("api_key", apiKey).toString()
                            }
                            else -> {
                                failedPairAttempts++
                                if (failedPairAttempts >= 5) {
                                    failedPairAttempts = 0
                                    pairingBlockedUntil = now + 60_000
                                }
                                "401 Unauthorized" to """{"detail":"invalid pairing code"}"""
                            }
                        }
                    }
                    status = result.first
                    responseBody = result.second
                }
                !authorized -> {
                    status = "401 Unauthorized"
                    responseBody = """{"detail":"invalid API key"}"""
                }
                path == "/api/v1/state" -> {
                    status = "200 OK"
                    responseBody = state.json()
                }
                else -> {
                    status = "404 Not Found"
                    responseBody = """{"detail":"not found"}"""
                }
            }
            try {
                PrintWriter(it.getOutputStream()).use { out ->
                    out.print("HTTP/1.1 $status\r\n")
                    out.print("Content-Type: application/json; charset=utf-8\r\n")
                    out.print("Content-Length: ${responseBody.toByteArray().size}\r\n")
                    out.print("Connection: close\r\n\r\n")
                    out.print(responseBody)
                    out.flush()
                }
            } catch (error: Exception) {
                Log.w(TAG, "HTTP response failed", error)
            }
        }
    }

    companion object {
        private const val TAG = "OlaApiServer"
    }
}

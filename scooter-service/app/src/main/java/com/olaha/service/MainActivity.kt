package com.olaha.service

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.os.Bundle
import android.view.Gravity
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.content.ContextCompat
import com.google.zxing.BarcodeFormat
import com.google.zxing.MultiFormatWriter
import com.google.zxing.common.BitMatrix
import java.net.Inet4Address
import java.net.NetworkInterface
import kotlin.math.roundToInt

class MainActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ContextCompat.startForegroundService(this, Intent(this, TelemetryService::class.java))
        val pairingCode = TelemetryService.pairingCode(this)
        val host = localIpv4Address()
        val apiKey = TelemetryService.apiKey(this)
        val qrSize = (720 * 0.35).roundToInt()
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(24, 24, 24, 24)
        }
        val qrPayload = if (host.isBlank()) {
            "ola-scooter://pair?v=1&port=8765&code=$pairingCode"
        } else {
            "ola-scooter://pair?v=1&host=$host&port=8765&code=$pairingCode"
        }
        layout.addView(TextView(this).apply {
            text = buildString {
                appendLine("OlaHA Telemetry Service")
                appendLine("Version ${BuildConfig.VERSION_NAME} (build ${BuildConfig.VERSION_CODE})")
                appendLine()
                appendLine("Service status: running")
                appendLine("API host: ${host.ifBlank { "discover via mDNS" }}")
                appendLine("API port: 8765")
                appendLine()
                appendLine("Home Assistant pairing code:")
                appendLine(pairingCode)
                appendLine()
                appendLine("Open Home Assistant and add OlaHA Telemetry Service.")
                appendLine("Use mDNS discovery, then enter this code.")
                appendLine()
                appendLine("API key fallback:")
                append(apiKey)
            }
            textSize = 14f
            setTextIsSelectable(true)
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        })
        layout.addView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(qrSize, LinearLayout.LayoutParams.WRAP_CONTENT)
            addView(ImageView(this@MainActivity).apply {
                setImageBitmap(qrBitmap(qrPayload, qrSize))
                contentDescription = "Home Assistant pairing QR code"
                layoutParams = LinearLayout.LayoutParams(qrSize, qrSize)
            })
            addView(TextView(this@MainActivity).apply {
                text = "Scan for pairing"
                textSize = 11f
                gravity = Gravity.CENTER
                setPadding(0, 8, 0, 0)
            })
        })
        setContentView(layout)
    }

    private fun localIpv4Address(): String =
        runCatching {
            NetworkInterface.getNetworkInterfaces().toList()
                .flatMap { it.inetAddresses.toList() }
                .filterIsInstance<Inet4Address>()
                .firstOrNull { !it.isLoopbackAddress && it.isSiteLocalAddress }
                ?.hostAddress
        }.getOrNull() ?: ""

    private fun qrBitmap(value: String, size: Int): Bitmap {
        val matrix: BitMatrix = MultiFormatWriter().encode(
            value, BarcodeFormat.QR_CODE, size, size
        )
        return Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888).also { bitmap ->
            for (x in 0 until size) {
                for (y in 0 until size) {
                    bitmap.setPixel(x, y, if (matrix[x, y]) 0xff000000.toInt() else 0xffffffff.toInt())
                }
            }
        }
    }
}

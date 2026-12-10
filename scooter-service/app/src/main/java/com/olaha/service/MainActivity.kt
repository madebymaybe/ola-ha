package com.olaha.service

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.TextView
import androidx.core.content.ContextCompat

class MainActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ContextCompat.startForegroundService(this, Intent(this, TelemetryService::class.java))
        val text = TextView(this)
        text.text = "Ola telemetry service running.\n\nAPI: port 8765\n\nHome Assistant pairing code:\n${TelemetryService.pairingCode(this)}\n\nAPI key (fallback):\n${TelemetryService.apiKey(this)}"
        text.setPadding(32, 64, 32, 32)
        setContentView(text)
    }
}

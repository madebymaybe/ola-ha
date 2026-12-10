package com.olaha.service

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.os.IBinder
import androidx.core.app.NotificationCompat
import com.google.protobuf.Empty
import io.grpc.ManagedChannel
import io.grpc.okhttp.OkHttpChannelBuilder
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import kotlinx.coroutines.isActive
import wifican.WifiCanRpcGrpcKt
import java.util.concurrent.TimeUnit

class TelemetryService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val state = StateStore()
    private lateinit var decoder: CanDecoder
    private var api: ApiServer? = null
    private var nsd: NsdAdvertiser? = null
    private var channel: ManagedChannel? = null

    override fun onCreate() {
        super.onCreate()
        decoder = CanDecoder(this)
        createChannel()
        startForeground(NOTIFICATION_ID, notification())
        api = ApiServer(state, apiKey(this), pairingCode(this)).also { it.start() }
        nsd = NsdAdvertiser(this).also { it.start() }
        scope.launch { collectCan() }
    }

    private fun createChannel() {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL, "Ola telemetry", NotificationManager.IMPORTANCE_LOW)
        )
    }

    private fun notification(): Notification =
        NotificationCompat.Builder(this, CHANNEL)
            .setContentTitle("Ola telemetry service")
            .setContentText("Read-only scooter telemetry API on port 8765")
            .setSmallIcon(android.R.drawable.stat_sys_data_bluetooth)
            .setOngoing(true)
            .build()

    private suspend fun collectCan() {
        while (scope.isActive) {
            try {
                channel = OkHttpChannelBuilder.forAddress("127.0.0.1", 50005)
                    .usePlaintext()
                    .keepAliveTime(30, TimeUnit.SECONDS)
                    .build()
                val stub = WifiCanRpcGrpcKt.WifiCanRpcCoroutineStub(channel!!)
                state.connected = true
                var count = 0
                var second = System.currentTimeMillis()
                stub.readCanStream(Empty.getDefaultInstance()).collect { packet ->
                    decoder.decode(packet.canFrame.toByteArray())?.let { apply(it) }
                    state.frames.incrementAndGet()
                    count++
                    val now = System.currentTimeMillis()
                    if (now - second >= 1000) {
                        state.framesPerSecond = count
                        count = 0
                        second = now
                    }
                }
            } catch (_: Exception) {
                state.connected = false
                delay(2000)
            } finally {
                channel?.shutdownNow()
                channel = null
            }
        }
    }

    private fun apply(frame: DecodedFrame) {
        val s = frame.signals
        when (frame.id) {
            850 -> {
                state.batteryPercent = percent(s["Display_SoC"])
                state.batteryHealthPercent = s["SOH_Disp"] ?: s["Pack_SoH"]
            }
            288 -> {
                state.batteryPercent = percent(s["Overall_SOC"])
                state.batteryCurrent = s["Overall_Battery_Current"]
                state.chargingCurrentA = positive(s["Overall_Battery_Current"])
                state.chargingVoltageV = s["Overall_Charge_Voltage_limit"]
                derivePower()
            }
            284 -> state.batteryPercent = percent(s["Pack_SOC_00"])
            336 -> {
                state.packVoltage = s["Bus_Voltage_00"]
                state.batteryPercent = percent(s["Available_Capacity_00"])
                state.batteryHealthPercent = percent(s["Pack_SoH"])
                state.cellVoltageDeltaV = s["Delta_Voltage_00"]
            }
            787 -> {
                state.speedKmh = s["Vehicle_speed_in_kmph"]
                state.motorTemperatureC = s["Motor_Temprature"] ?: s["Motor_Temperature"]
                state.controllerTemperatureC = s["MCU_Temperatute"] ?: s["MCU_Temperature"]
            }
            850 + 1 -> {
                state.rangeKm = s["Vehicle_Range"] ?: s["Vehicle_Range_Normal"]
                state.sideStandUp = s["Side_Stand_Status"] == 0.0
            }
            0x144 -> state.locked = s["Vehicle_state_BCM_ULock"] == 1.0
            0x180 -> {
                state.chargingRatePercent = s["Charging_Rate"]
                state.chargingVoltageV = s["DC_output_voltage_limit_parameter"]
                if (state.chargerPluggedIn == null) {
                    state.charging = (state.chargingRatePercent ?: 0.0) > 0
                }
                derivePower()
            }
            400 -> {
                state.chargeTimeTo80SlowMin = s["Time_to_chargeSC_80"]
                state.chargeTimeToFullSlowMin = s["Time_to_Full_chargeSC_00"]
                state.chargeTimeTo80FastMin = s["Time_to_chargeFC_80"]
                state.chargeTimeToFullFastMin = s["Time_to_chargeFC_100"]
            }
            352 -> {
                state.packTemperatureC = s["Effective_Battery_Temperature_00"]
                state.packTemperatureMinC = s["Battery_Temperature_Min_00"]
                state.packTemperatureMaxC = s["Battery_Temperature_Max_00"]
            }
            420 -> {
                state.packTemperatureMinC = listOfNotNull(
                    s["BMS00_Pack_Temperature_01"], s["BMS00_Pack_Temperature_02"],
                    s["BMS00_Pack_Temperature_03"], s["BMS00_Pack_Temperature_04"]
                ).minOrNull()
                state.packTemperatureMaxC = listOfNotNull(
                    s["BMS00_Pack_Temperature_01"], s["BMS00_Pack_Temperature_02"],
                    s["BMS00_Pack_Temperature_03"], s["BMS00_Pack_Temperature_04"]
                ).maxOrNull()
            }
            423 -> {
                state.packTemperatureC = s["BMS00_Battery_Temperature_Display"]
                state.packTemperatureMinC = listOfNotNull(
                    s["BMS00_Pack_Temperature_05"], s["BMS00_Pack_Temperature_06"]
                ).minOrNull()
                state.packTemperatureMaxC = listOfNotNull(
                    s["BMS00_Pack_Temperature_05"], s["BMS00_Pack_Temperature_06"]
                ).maxOrNull()
            }
            424 -> {
                state.packVoltage = s["BMS00_Battery_Pack_Voltage_Measured"]
                state.pduTemperatureC = listOfNotNull(
                    s["BMS00_PDU_Temperature_01"], s["BMS00_PDU_Temperature_02"]
                ).maxOrNull()
                state.balancingTemperatureC = s["BMS00_Cell_Balancing_Temperature"]
            }
            368 -> {
                state.cellVoltageMinV = s["BMS0_Cell_Min_Voltage"]
                state.cellVoltageMaxV = s["BMS0_Cell_Max_Voltage"]
            }
            531 -> {
                state.chargingCurrentA = s["Charging_Current_Available_range"]
                state.chargingVoltageV = s["Charging_Voltage_Available_range"]
                derivePower()
            }
            1289 -> {
                state.chargingCurrentA = s["DC_output_current"]
                state.chargingVoltageV = s["Output_voltage"]
                derivePower()
            }
            1581 -> {
                state.chargerPluggedIn = (s["Charger_Plugged_In"] ?: 0.0) > 0
                state.charging = state.chargerPluggedIn
            }
            0x356, 323 -> s["Odometer"]?.let {
                state.odometerKm = if (it > 1000) it / 1000 else it
            }
            1780 -> {
                state.rangeEcoKm = s["Vehicle_Range_Limp"]
                state.rangeKm = s["Vehicle_Range_Normal"] ?: state.rangeKm
                state.rangeSportKm = s["Vehicle_Range_Sport"]
            }
        }
        state.updatedAt = java.time.Instant.now().toString()
    }

    private fun derivePower() {
        val amps = state.chargingCurrentA
        val volts = state.chargingVoltageV
        if (amps != null && volts != null) state.chargingPowerW = kotlin.math.abs(amps * volts)
    }

    private fun percent(value: Double?): Double? = value?.let {
        when {
            it in 0.0..1.0 -> it * 100
            it in 0.0..100.0 -> it
            it <= 10000.0 -> it / 100
            else -> null
        }
    }

    private fun positive(value: Double?): Double? = value?.let { kotlin.math.abs(it) }

    override fun onDestroy() {
        nsd?.stop()
        api?.stop()
        channel?.shutdownNow()
        scope.cancel()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        private const val CHANNEL = "ola_telemetry"
        private const val NOTIFICATION_ID = 8765
        private const val PREFS = "ola_telemetry"
        private const val KEY = "api_key"
        private const val PAIRING_KEY = "pairing_code"

        fun apiKey(context: Context): String {
            val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            return prefs.getString(KEY, null) ?: java.util.UUID.randomUUID().toString().also {
                prefs.edit().putString(KEY, it).apply()
            }
        }

        fun pairingCode(context: Context): String {
            val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            return prefs.getString(PAIRING_KEY, null) ?: (100000..999999).random().toString().also {
                prefs.edit().putString(PAIRING_KEY, it).apply()
            }
        }
    }
}

package com.olaha.service

import org.json.JSONObject
import java.util.concurrent.atomic.AtomicLong

class StateStore {
    @Volatile var connected = false
    @Volatile var batteryPercent: Double? = null
    @Volatile var batteryHealthPercent: Double? = null
    @Volatile var rangeKm: Double? = null
    @Volatile var rangeEcoKm: Double? = null
    @Volatile var rangeSportKm: Double? = null
    @Volatile var speedKmh: Double? = null
    @Volatile var odometerKm: Double? = null
    @Volatile var packVoltage: Double? = null
    @Volatile var batteryCurrent: Double? = null
    @Volatile var chargingCurrentA: Double? = null
    @Volatile var chargingVoltageV: Double? = null
    @Volatile var chargingPowerW: Double? = null
    @Volatile var motorTemperatureC: Double? = null
    @Volatile var controllerTemperatureC: Double? = null
    @Volatile var packTemperatureC: Double? = null
    @Volatile var packTemperatureMinC: Double? = null
    @Volatile var packTemperatureMaxC: Double? = null
    @Volatile var pduTemperatureC: Double? = null
    @Volatile var balancingTemperatureC: Double? = null
    @Volatile var chargingRatePercent: Double? = null
    @Volatile var charging: Boolean? = null
    @Volatile var chargerPluggedIn: Boolean? = null
    @Volatile var chargeTimeTo80SlowMin: Double? = null
    @Volatile var chargeTimeToFullSlowMin: Double? = null
    @Volatile var chargeTimeTo80FastMin: Double? = null
    @Volatile var chargeTimeToFullFastMin: Double? = null
    @Volatile var cellVoltageMinV: Double? = null
    @Volatile var cellVoltageMaxV: Double? = null
    @Volatile var cellVoltageDeltaV: Double? = null
    @Volatile var locked: Boolean? = null
    @Volatile var sideStandUp: Boolean? = null
    @Volatile var updatedAt: String? = null
    val frames = AtomicLong(0)
    @Volatile var framesPerSecond = 0

    fun json(): String = JSONObject().apply {
        put("connected", connected)
        putNullable("battery_percent", batteryPercent)
        putNullable("battery_health_percent", batteryHealthPercent)
        putNullable("range_km", rangeKm)
        putNullable("range_eco_km", rangeEcoKm)
        putNullable("range_sport_km", rangeSportKm)
        putNullable("speed_kmh", speedKmh)
        putNullable("odometer_km", odometerKm)
        putNullable("pack_voltage", packVoltage)
        putNullable("battery_current", batteryCurrent)
        putNullable("charging_current_a", chargingCurrentA)
        putNullable("charging_voltage_v", chargingVoltageV)
        putNullable("charging_power_w", chargingPowerW)
        putNullable("motor_temperature_c", motorTemperatureC)
        putNullable("controller_temperature_c", controllerTemperatureC)
        putNullable("pack_temperature_c", packTemperatureC)
        putNullable("pack_temperature_min_c", packTemperatureMinC)
        putNullable("pack_temperature_max_c", packTemperatureMaxC)
        putNullable("pdu_temperature_c", pduTemperatureC)
        putNullable("balancing_temperature_c", balancingTemperatureC)
        putNullable("charging_rate_percent", chargingRatePercent)
        putNullable("charging", charging)
        putNullable("charger_plugged_in", chargerPluggedIn)
        putNullable("charge_time_to_80_slow_min", chargeTimeTo80SlowMin)
        putNullable("charge_time_to_full_slow_min", chargeTimeToFullSlowMin)
        putNullable("charge_time_to_80_fast_min", chargeTimeTo80FastMin)
        putNullable("charge_time_to_full_fast_min", chargeTimeToFullFastMin)
        putNullable("cell_voltage_min_v", cellVoltageMinV)
        putNullable("cell_voltage_max_v", cellVoltageMaxV)
        putNullable("cell_voltage_delta_v", cellVoltageDeltaV)
        putNullable("locked", locked)
        putNullable("side_stand_up", sideStandUp)
        put("frames_per_second", framesPerSecond)
        putNullable("updated_at", updatedAt)
    }.toString()

    private fun JSONObject.putNullable(name: String, value: Any?) {
        put(name, value ?: JSONObject.NULL)
    }
}

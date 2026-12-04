package dev.stridelog.app

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Bundle
import android.os.IBinder
import android.os.Looper
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat

/**
 * Records GPS fixes while the screen is off. It runs as a foreground service of
 * type "location", so Android keeps it alive and shows a notification. It must be
 * started while the app is on screen.
 */
class RecordingService : Service() {
    private lateinit var database: RecordingDatabase
    private lateinit var locationManager: LocationManager
    private var recordingId: Long? = null
    private var tally = StepTally()
    private var stepEvents = 0

    private val stepListener = object : SensorEventListener {
        override fun onSensorChanged(event: SensorEvent) {
            tally.add(event.values[0])
            RecordingState.sensorSteps = tally.steps()
            // Save now and then, so a crash does not lose the whole count.
            if (++stepEvents % 50 == 0) saveSensorSteps()
        }

        override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
    }

    private val listener = object : LocationListener {
        override fun onLocationChanged(location: Location) = save(location)

        override fun onProviderEnabled(provider: String) = Unit

        override fun onProviderDisabled(provider: String) = Unit

        @Deprecated("Deprecated in Java")
        override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) = Unit
    }

    override fun onCreate() {
        super.onCreate()
        database = RecordingDatabase(this)
        locationManager = getSystemService(LOCATION_SERVICE) as LocationManager
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> {
                val name = intent.getStringExtra(EXTRA_TYPE) ?: ActivityType.WALK.apiName
                begin(ActivityType.fromApiName(name))
            }
            else -> finish()
        }
        // If Android ends the service, the points already saved stay on the phone.
        return START_NOT_STICKY
    }

    private fun begin(type: ActivityType) {
        if (recordingId != null) return
        createChannel()
        try {
            ServiceCompat.startForeground(
                this,
                NOTIFICATION_ID,
                notification(type),
                ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION,
            )
        } catch (e: Exception) {
            fail("Android would not start the recording service.")
            return
        }
        val granted = checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) ==
            PackageManager.PERMISSION_GRANTED
        if (!granted || !locationManager.isProviderEnabled(LocationManager.GPS_PROVIDER)) {
            fail("Allow precise location and turn on Location, then try again.")
            return
        }
        val id = database.startRecording(type, System.currentTimeMillis())
        recordingId = id
        RecordingState.activeId = id
        RecordingState.pointCount = 0
        RecordingState.lastAccuracyMetres = null
        RecordingState.message = null
        RecordingState.sensorSteps = null
        tally = StepTally()
        stepEvents = 0
        startStepCounter()
        try {
            locationManager.requestLocationUpdates(
                LocationManager.GPS_PROVIDER, 1000L, 0f, listener, Looper.getMainLooper(),
            )
        } catch (e: SecurityException) {
            finish()
            fail("Allow precise location, then try again.")
        }
    }

    private fun save(location: Location) {
        val id = recordingId ?: return
        val point = TrackPoint(
            timeMillis = location.time,
            lat = location.latitude,
            lon = location.longitude,
            elevation = if (location.hasAltitude()) location.altitude else null,
            accuracy = if (location.hasAccuracy()) location.accuracy else null,
        )
        database.addPoint(id, point)
        RecordingState.pointCount += 1
        RecordingState.lastAccuracyMetres = point.accuracy
    }

    private fun finish() {
        locationManager.removeUpdates(listener)
        stopStepCounter()
        saveSensorSteps()
        recordingId?.let {
            database.finishRecording(it, System.currentTimeMillis())
            UploadScheduler.enqueueIfConfigured(this)
        }
        recordingId = null
        RecordingState.activeId = null
        ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    /** Counts steps with the phone's step sensor, if there is one and it is allowed. */
    private fun startStepCounter() {
        val allowed = checkSelfPermission(Manifest.permission.ACTIVITY_RECOGNITION) ==
            PackageManager.PERMISSION_GRANTED
        if (!allowed) return
        val manager = getSystemService(SENSOR_SERVICE) as SensorManager
        val sensor = manager.getDefaultSensor(Sensor.TYPE_STEP_COUNTER) ?: return
        manager.registerListener(stepListener, sensor, SensorManager.SENSOR_DELAY_NORMAL)
    }

    private fun stopStepCounter() {
        (getSystemService(SENSOR_SERVICE) as SensorManager).unregisterListener(stepListener)
    }

    private fun saveSensorSteps() {
        val id = recordingId ?: return
        database.setSensorSteps(id, tally.steps())
    }

    private fun fail(message: String) {
        RecordingState.message = message
        finish()
    }

    override fun onDestroy() {
        if (recordingId != null) finish()
        database.close()
        super.onDestroy()
    }

    private fun createChannel() {
        val channel = NotificationChannel(
            CHANNEL_ID, "Recording", NotificationManager.IMPORTANCE_LOW,
        )
        getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    private fun notification(type: ActivityType): Notification {
        val open = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE,
        )
        val stop = PendingIntent.getService(
            this, 1,
            Intent(this, RecordingService::class.java).setAction(ACTION_STOP),
            PendingIntent.FLAG_IMMUTABLE,
        )
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_menu_mylocation)
            .setContentTitle("Recording a ${type.label.lowercase()}")
            .setContentText("StrideLog is using your location.")
            .setContentIntent(open)
            .addAction(0, "Stop", stop)
            .setOngoing(true)
            .build()
    }

    companion object {
        const val ACTION_START = "dev.stridelog.app.START"
        const val ACTION_STOP = "dev.stridelog.app.STOP"
        const val EXTRA_TYPE = "type"
        private const val CHANNEL_ID = "recording"
        private const val NOTIFICATION_ID = 1
    }
}

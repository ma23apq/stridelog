package dev.stridelog.app

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID
import java.util.concurrent.TimeUnit

/** Sends one finished recording to the server. Safe to run again after any failure. */
class Uploader(
    private val database: RecordingDatabase,
    private val baseUrl: String,
    private val token: String,
) {
    fun upload(recordingId: Long): UploadOutcome {
        val info = database.uploadInfo(recordingId) ?: return UploadOutcome.OK
        val clientId = info.clientId ?: UUID.randomUUID().toString()
            .also { database.setClientId(recordingId, it) }

        var serverId = info.serverId
        if (serverId == null) {
            val reply = send("POST", "/api/activities", buildActivityJson(info.name, info.type, clientId))
            val failure = fail(recordingId, reply)
            if (failure != null) return failure
            serverId = parseActivityId(reply.body)
                ?: return finalFailure(recordingId, UploadOutcome.REJECTED, "no activity id came back")
            database.setServerId(recordingId, serverId)
        }

        for (batch in splitIntoBatches(database.points(recordingId))) {
            val reply = send("POST", "/api/activities/$serverId/points", buildPointsJson(batch))
            val failure = fail(recordingId, reply)
            if (failure != null) return failure
        }
        // Rides have no steps, and the server refuses them.
        val steps = info.sensorSteps
        if (steps != null && info.type != ActivityType.CYCLE) {
            val reply = send("PUT", "/api/activities/$serverId/sensor-steps", buildSensorStepsJson(steps))
            val failure = fail(recordingId, reply)
            if (failure != null) return failure
        }
        database.markUploaded(recordingId, System.currentTimeMillis())
        return UploadOutcome.OK
    }

    private class Reply(val code: Int, val body: String)

    /** Records the failure on the recording and returns it, or null if the reply was fine. */
    private fun fail(recordingId: Long, reply: Reply): UploadOutcome? {
        val outcome = if (reply.code == NO_CONNECTION) UploadOutcome.RETRY else classifyStatus(reply.code)
        if (outcome == UploadOutcome.OK) return null
        return finalFailure(recordingId, outcome, parseErrorMessage(reply.body))
    }

    private fun finalFailure(recordingId: Long, outcome: UploadOutcome, detail: String?): UploadOutcome {
        // Only a failure that repeating cannot fix is final; the user can retry it by hand.
        val isFinal = outcome != UploadOutcome.RETRY
        database.setUploadError(recordingId, describeFailure(outcome, detail), isFinal)
        return outcome
    }

    private fun send(method: String, path: String, body: String): Reply {
        return try {
            val connection = URL(baseUrl + path).openConnection() as HttpURLConnection
            try {
                connection.requestMethod = method
                connection.connectTimeout = 15_000
                connection.readTimeout = 30_000
                connection.setRequestProperty("Authorization", "Bearer $token")
                connection.setRequestProperty("Content-Type", "application/json")
                connection.doOutput = true
                connection.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
                val code = connection.responseCode
                val stream = if (code >= 400) connection.errorStream else connection.inputStream
                Reply(code, stream?.bufferedReader()?.use { it.readText() } ?: "")
            } finally {
                connection.disconnect()
            }
        } catch (e: IOException) {
            Reply(NO_CONNECTION, "")
        }
    }

    private companion object {
        const val NO_CONNECTION = -1
    }
}

/** Runs the uploads in the background, waiting for a network and backing off after failures. */
class UploadWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result {
        val settings = SettingsStore(applicationContext)
        val baseUrl = settings.serverUrl
        val token = settings.token()
        if (baseUrl == null || token == null) return Result.failure()

        val database = RecordingDatabase(applicationContext)
        try {
            val uploader = Uploader(database, baseUrl, token)
            var retry = false
            for (id in database.pendingUploadIds()) {
                when (uploader.upload(id)) {
                    UploadOutcome.RETRY -> retry = true
                    UploadOutcome.AUTH -> return Result.failure()
                    else -> Unit
                }
            }
            return if (retry) Result.retry() else Result.success()
        } finally {
            database.close()
        }
    }
}

object UploadScheduler {
    fun enqueueIfConfigured(context: Context) {
        if (!SettingsStore(context).isConfigured()) return
        val request = OneTimeWorkRequestBuilder<UploadWorker>()
            .setConstraints(
                Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build(),
            )
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .build()
        WorkManager.getInstance(context.applicationContext)
            .enqueueUniqueWork("upload", ExistingWorkPolicy.REPLACE, request)
    }
}

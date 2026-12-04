package dev.stridelog.app

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import java.time.Instant
import java.util.UUID

/** Recordings stay on the phone until the user deletes them. */
class RecordingDatabase(context: Context) :
    SQLiteOpenHelper(context.applicationContext, "recordings.db", null, 3) {

    override fun onConfigure(db: SQLiteDatabase) {
        db.setForeignKeyConstraintsEnabled(true)
        // The service writes while the screen and the uploader read.
        db.enableWriteAheadLogging()
    }

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            "CREATE TABLE recording (" +
                "id INTEGER PRIMARY KEY AUTOINCREMENT, " +
                "name TEXT NOT NULL, type TEXT NOT NULL, " +
                "started_at INTEGER NOT NULL, finished_at INTEGER, " +
                "client_id TEXT, server_id INTEGER, uploaded_at INTEGER, " +
                "upload_error TEXT, upload_failed INTEGER NOT NULL DEFAULT 0, " +
                "sensor_steps INTEGER)",
        )
        db.execSQL(
            "CREATE TABLE track_point (" +
                "recording_id INTEGER NOT NULL REFERENCES recording (id) ON DELETE CASCADE, " +
                "time_ms INTEGER NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, " +
                "elevation REAL, accuracy REAL, " +
                "PRIMARY KEY (recording_id, time_ms))",
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        if (oldVersion < 2) {
            for (column in listOf(
                "client_id TEXT", "server_id INTEGER", "uploaded_at INTEGER",
                "upload_error TEXT", "upload_failed INTEGER NOT NULL DEFAULT 0",
            )) {
                db.execSQL("ALTER TABLE recording ADD COLUMN $column")
            }
        }
        if (oldVersion < 3) {
            db.execSQL("ALTER TABLE recording ADD COLUMN sensor_steps INTEGER")
        }
    }

    fun startRecording(type: ActivityType, nowMillis: Long): Long {
        val values = ContentValues().apply {
            put("name", defaultName(type, Instant.ofEpochMilli(nowMillis)))
            put("type", type.apiName)
            put("started_at", nowMillis)
            put("client_id", UUID.randomUUID().toString())
        }
        return writableDatabase.insertOrThrow("recording", null, values)
    }

    /** Saves a finished made-up walk, so uploads can be tried without GPS. */
    fun addTestRecording(nowMillis: Long): Long {
        val points = fakeWalk(nowMillis)
        val db = writableDatabase
        db.beginTransaction()
        try {
            val values = ContentValues().apply {
                put("name", TEST_RECORDING_NAME)
                put("type", ActivityType.WALK.apiName)
                put("started_at", points.first().timeMillis)
                put("finished_at", points.last().timeMillis)
                put("client_id", UUID.randomUUID().toString())
                // Made up as well, so the sensor steps upload can be tried indoors.
                put("sensor_steps", TEST_SENSOR_STEPS)
            }
            val id = db.insertOrThrow("recording", null, values)
            points.forEach { addPoint(id, it) }
            db.setTransactionSuccessful()
            return id
        } finally {
            db.endTransaction()
        }
    }

    fun addPoint(recordingId: Long, point: TrackPoint) {
        val values = ContentValues().apply {
            put("recording_id", recordingId)
            put("time_ms", point.timeMillis)
            put("lat", point.lat)
            put("lon", point.lon)
            put("elevation", point.elevation)
            put("accuracy", point.accuracy)
        }
        // A repeated timestamp is ignored, as it is on the server.
        writableDatabase.insertWithOnConflict(
            "track_point", null, values, SQLiteDatabase.CONFLICT_IGNORE,
        )
    }

    fun finishRecording(recordingId: Long, nowMillis: Long) {
        val values = ContentValues().apply { put("finished_at", nowMillis) }
        writableDatabase.update("recording", values, "id = ?", arrayOf(recordingId.toString()))
    }

    /** After a crash, a recording may never have been closed; close it at its last point. */
    fun closeUnfinishedRecordings() {
        writableDatabase.execSQL(
            "UPDATE recording SET finished_at = COALESCE(" +
                "(SELECT MAX(time_ms) FROM track_point WHERE recording_id = recording.id), " +
                "started_at) WHERE finished_at IS NULL",
        )
    }

    fun deleteRecording(recordingId: Long) {
        writableDatabase.delete("recording", "id = ?", arrayOf(recordingId.toString()))
    }

    fun recordings(): List<RecordingInfo> {
        val sql = "SELECT r.id, r.name, r.type, r.started_at, r.finished_at, " +
            "(SELECT COUNT(*) FROM track_point p WHERE p.recording_id = r.id), " +
            "r.uploaded_at, r.upload_error, r.sensor_steps " +
            "FROM recording r ORDER BY r.id DESC"
        readableDatabase.rawQuery(sql, null).use { cursor ->
            val result = mutableListOf<RecordingInfo>()
            while (cursor.moveToNext()) {
                result += RecordingInfo(
                    id = cursor.getLong(0),
                    name = cursor.getString(1),
                    type = ActivityType.fromApiName(cursor.getString(2)),
                    startedAtMillis = cursor.getLong(3),
                    finishedAtMillis = if (cursor.isNull(4)) null else cursor.getLong(4),
                    pointCount = cursor.getInt(5),
                    uploadedAtMillis = if (cursor.isNull(6)) null else cursor.getLong(6),
                    uploadError = if (cursor.isNull(7)) null else cursor.getString(7),
                    sensorSteps = if (cursor.isNull(8)) null else cursor.getLong(8),
                )
            }
            return result
        }
    }

    /** Finished recordings with points that still have to be sent and have not failed for good. */
    fun pendingUploadIds(): List<Long> {
        val sql = "SELECT r.id FROM recording r WHERE r.finished_at IS NOT NULL " +
            "AND r.uploaded_at IS NULL AND r.upload_failed = 0 " +
            "AND EXISTS (SELECT 1 FROM track_point p WHERE p.recording_id = r.id) ORDER BY r.id"
        readableDatabase.rawQuery(sql, null).use { cursor ->
            val result = mutableListOf<Long>()
            while (cursor.moveToNext()) result += cursor.getLong(0)
            return result
        }
    }

    fun uploadInfo(recordingId: Long): UploadInfo? {
        val sql = "SELECT name, type, client_id, server_id, sensor_steps FROM recording WHERE id = ?"
        readableDatabase.rawQuery(sql, arrayOf(recordingId.toString())).use { cursor ->
            if (!cursor.moveToFirst()) return null
            return UploadInfo(
                name = cursor.getString(0),
                type = ActivityType.fromApiName(cursor.getString(1)),
                clientId = if (cursor.isNull(2)) null else cursor.getString(2),
                serverId = if (cursor.isNull(3)) null else cursor.getLong(3),
                sensorSteps = if (cursor.isNull(4)) null else cursor.getLong(4),
            )
        }
    }

    private fun update(recordingId: Long, values: ContentValues) {
        writableDatabase.update("recording", values, "id = ?", arrayOf(recordingId.toString()))
    }

    fun setSensorSteps(recordingId: Long, steps: Long?) = update(
        recordingId,
        ContentValues().apply { if (steps == null) putNull("sensor_steps") else put("sensor_steps", steps) },
    )

    fun setClientId(recordingId: Long, clientId: String) =
        update(recordingId, ContentValues().apply { put("client_id", clientId) })

    fun setServerId(recordingId: Long, serverId: Long) =
        update(recordingId, ContentValues().apply { put("server_id", serverId) })

    fun markUploaded(recordingId: Long, nowMillis: Long) = update(
        recordingId,
        ContentValues().apply {
            put("uploaded_at", nowMillis)
            putNull("upload_error")
            put("upload_failed", 0)
        },
    )

    fun setUploadError(recordingId: Long, message: String, final: Boolean) = update(
        recordingId,
        ContentValues().apply {
            put("upload_error", message)
            put("upload_failed", if (final) 1 else 0)
        },
    )

    /** Lets the user try a failed recording again. */
    fun resetUpload(recordingId: Long) = update(
        recordingId,
        ContentValues().apply {
            putNull("upload_error")
            put("upload_failed", 0)
        },
    )

    fun points(recordingId: Long): List<TrackPoint> {
        val sql = "SELECT time_ms, lat, lon, elevation, accuracy FROM track_point " +
            "WHERE recording_id = ? ORDER BY time_ms"
        readableDatabase.rawQuery(sql, arrayOf(recordingId.toString())).use { cursor ->
            val result = mutableListOf<TrackPoint>()
            while (cursor.moveToNext()) {
                result += TrackPoint(
                    timeMillis = cursor.getLong(0),
                    lat = cursor.getDouble(1),
                    lon = cursor.getDouble(2),
                    elevation = if (cursor.isNull(3)) null else cursor.getDouble(3),
                    accuracy = if (cursor.isNull(4)) null else cursor.getFloat(4),
                )
            }
            return result
        }
    }
}

package dev.stridelog.app

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import java.time.Instant

/** Recordings stay on the phone until the user deletes them. */
class RecordingDatabase(context: Context) :
    SQLiteOpenHelper(context.applicationContext, "recordings.db", null, 1) {

    override fun onConfigure(db: SQLiteDatabase) {
        db.setForeignKeyConstraintsEnabled(true)
    }

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            "CREATE TABLE recording (" +
                "id INTEGER PRIMARY KEY AUTOINCREMENT, " +
                "name TEXT NOT NULL, type TEXT NOT NULL, " +
                "started_at INTEGER NOT NULL, finished_at INTEGER)",
        )
        db.execSQL(
            "CREATE TABLE track_point (" +
                "recording_id INTEGER NOT NULL REFERENCES recording (id) ON DELETE CASCADE, " +
                "time_ms INTEGER NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, " +
                "elevation REAL, accuracy REAL, " +
                "PRIMARY KEY (recording_id, time_ms))",
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit

    fun startRecording(type: ActivityType, nowMillis: Long): Long {
        val values = ContentValues().apply {
            put("name", defaultName(type, Instant.ofEpochMilli(nowMillis)))
            put("type", type.apiName)
            put("started_at", nowMillis)
        }
        return writableDatabase.insertOrThrow("recording", null, values)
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
            "(SELECT COUNT(*) FROM track_point p WHERE p.recording_id = r.id) " +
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
                )
            }
            return result
        }
    }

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

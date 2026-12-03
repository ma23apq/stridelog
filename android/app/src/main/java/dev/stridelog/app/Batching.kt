package dev.stridelog.app

/** Points are uploaded in batches; the server accepts at most 5000 per request. */
const val UPLOAD_BATCH_SIZE = 500

fun <T> splitIntoBatches(items: List<T>, size: Int = UPLOAD_BATCH_SIZE): List<List<T>> {
    require(size > 0) { "batch size must be positive" }
    return items.chunked(size)
}

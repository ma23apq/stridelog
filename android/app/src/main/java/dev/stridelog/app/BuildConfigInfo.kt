package dev.stridelog.app

import android.content.Context

object BuildConfigInfo {
    /** The installed version, for example "0.4.0-dev (build 12)". */
    fun versionName(context: Context): String {
        val info = context.packageManager.getPackageInfo(context.packageName, 0)
        return "${info.versionName} (build ${info.longVersionCode})"
    }
}

// SPDX-License-Identifier: AGPL-3.0-or-later
// Sending in the background (the phone app design): soon after a photo is taken, every 6 hours, and when the app
// opens; on Wi-Fi (or another unmetered network) unless mobile data is turned on; never on low battery. The core
// does the sending; this decides when.
package app.homepix

import android.content.Context
import android.provider.MediaStore
import androidx.core.content.edit
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.Duration
import java.util.concurrent.TimeUnit

const val SENDING = "sending"
const val MOBILE_DATA = "mobileData"

fun constraintsFor(mobileData: Boolean): Constraints = constraintsBuilder(mobileData).build()

private fun constraintsBuilder(mobileData: Boolean) = Constraints.Builder()
    .setRequiredNetworkType(if (mobileData) NetworkType.CONNECTED else NetworkType.UNMETERED)
    .setRequiresBatteryNotLow(true)

object Sending {
    private const val EVERY = "send-every-6-hours"
    private const val WATCH = "send-new-photos"
    private const val NOW = "send-now"

    private fun on(context: Context) = prefs(context).getBoolean(SENDING, false)
    private fun mobileData(context: Context) = prefs(context).getBoolean(MOBILE_DATA, false)

    /** Sending on (or its settings changed): the jobs are set up again with today's rules; or all stopped. */
    fun schedule(context: Context) {
        if (!on(context)) return stop(context)
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            EVERY, ExistingPeriodicWorkPolicy.UPDATE,
            PeriodicWorkRequestBuilder<SendWorker>(6, TimeUnit.HOURS).setConstraints(constraintsFor(mobileData(context))).build(),
        )
        watch(context, ExistingWorkPolicy.REPLACE)
        now(context)
    }

    /** Wake up when the gallery changes (once: the job sets it again each time it runs). */
    fun watch(context: Context, policy: ExistingWorkPolicy) {
        val c = constraintsBuilder(mobileData(context))
            .addContentUriTrigger(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, true)
            .addContentUriTrigger(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, true)
            .setTriggerContentUpdateDelay(Duration.ofSeconds(10))
            .setTriggerContentMaxDelay(Duration.ofSeconds(60))
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork(
            WATCH, policy, OneTimeWorkRequestBuilder<SendWorker>().setConstraints(c).addTag("watch").build(),
        )
    }

    /** Send now (the app opened, or Send now was pressed). */
    fun now(context: Context) {
        if (!on(context)) return
        WorkManager.getInstance(context).enqueueUniqueWork(
            NOW, ExistingWorkPolicy.KEEP,
            OneTimeWorkRequestBuilder<SendWorker>().setConstraints(constraintsFor(mobileData(context))).build(),
        )
    }

    fun stop(context: Context) {
        val wm = WorkManager.getInstance(context)
        listOf(EVERY, WATCH, NOW).forEach { wm.cancelUniqueWork(it) }
    }

    /** One run: the core sends what's new; what happened is kept for the app's settings screen. */
    suspend fun run(context: Context): Boolean {
        if (!on(context) || !canReadPhotos(context)) return true
        val core = withContext(Dispatchers.IO) { CoreHolder.get(context) }
        for (i in 0 until 30) { // (Tailscale coming up: up to a minute)
            if (withContext(Dispatchers.IO) { core.signIn() } == "in") break
            if (i == 29) return false
            delay(2000)
        }
        if (!core.paired()) return true
        val problem = coroutineScope {
            val stopper = launch { try { awaitCancellation() } finally { core.stopSending() } } // (the phone wants its time back)
            try {
                withContext(Dispatchers.IO) {
                    runCatching { core.send(listJson(cameraFiles(context)), ContentFiles(context)) }.exceptionOrNull()?.message
                }
            } finally {
                stopper.cancel()
            }
        }
        prefs(context).edit { putString("lastStatus", core.status()); putString("problem", problem ?: "") }
        return problem == null
    }
}

class SendWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        if ("watch" in tags) Sending.watch(applicationContext, ExistingWorkPolicy.APPEND_OR_REPLACE)
        val ok = Sending.run(applicationContext)
        return if (ok || "watch" in tags) Result.success() else Result.retry()
    }
}

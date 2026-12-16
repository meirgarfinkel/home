// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/** Writes a problem to the phone's log (Android's logcat, the iPhone's console). */
expect fun report(what: String, problem: Throwable)

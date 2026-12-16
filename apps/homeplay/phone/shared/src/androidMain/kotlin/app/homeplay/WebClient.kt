// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import io.ktor.client.HttpClient
import io.ktor.client.engine.okhttp.OkHttp

actual fun webClient() = HttpClient(OkHttp)

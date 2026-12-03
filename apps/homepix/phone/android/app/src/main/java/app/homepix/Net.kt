// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homepix

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import app.homepix.homepixcore.Homepixcore
import org.json.JSONArray
import org.json.JSONObject
import java.net.NetworkInterface

/** Android 11 and later stop Go from listing the network interfaces, so the app gives them to the core: before it
 * starts, and whenever the network changes. */
object Net {
    @Volatile private var watching = false

    fun watch(context: Context) {
        give()
        if (watching) return
        watching = true
        val cm = context.getSystemService(ConnectivityManager::class.java)
        cm.registerDefaultNetworkCallback(object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) = give()
            override fun onLost(network: Network) = give()
            override fun onLinkPropertiesChanged(network: Network, lp: android.net.LinkProperties) = give()
        })
    }

    private fun give() {
        val list = JSONArray()
        runCatching { NetworkInterface.getNetworkInterfaces()?.toList().orEmpty() }.getOrDefault(emptyList()).forEach { ni ->
            val addrs = JSONArray()
            ni.interfaceAddresses.forEach { a ->
                val ip = a.address?.hostAddress?.substringBefore('%') ?: return@forEach
                addrs.put("$ip/${a.networkPrefixLength}")
            }
            list.put(
                JSONObject().put("name", ni.name).put("index", ni.index).put("mtu", runCatching { ni.mtu }.getOrDefault(1500))
                    .put("up", runCatching { ni.isUp }.getOrDefault(false)).put("addrs", addrs),
            )
        }
        runCatching { Homepixcore.setInterfaces(list.toString()) }
    }
}

// SPDX-License-Identifier: AGPL-3.0-or-later
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
        // InnerTubeX and its QuackJS are only published here
        maven("https://jitpack.io") { content { includeGroupByRegex("com\\.github\\..*") } }
    }
}
rootProject.name = "HomePlay"
include(":app")
// HomePlay on every phone (../shared), the paper on every phone (apps/phone-shell/paper), and what the Android apps
// share (apps/phone-shell/android): here, the update check
include(":shared")
project(":shared").projectDir = file("../shared")
include(":paper")
project(":paper").projectDir = file("../../../phone-shell/paper")
include(":shell")
project(":shell").projectDir = file("../../../phone-shell/android")

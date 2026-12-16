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
        // NewPipeExtractor and its nanojson are only published here
        maven("https://jitpack.io") { content { includeGroupByRegex("com\\.github\\..*") } }
    }
}
rootProject.name = "HomePlay"
include(":app")
// What the phone apps share on Android (apps/phone-shell): here, the paper look
include(":shared")
project(":shared").projectDir = file("../shared")
include(":shell")
project(":shell").projectDir = file("../../../phone-shell/android")

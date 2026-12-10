// SPDX-License-Identifier: AGPL-3.0-or-later
// homedocs' Android app: the HomeDocs page on the phone, through the phone core's own Tailscale (app/libs/
// homedocscore.aar, built by ../build-core.sh) and what both phone apps share (:shell).
import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

// The release key: the same one as HomePix's (~/.config/homepix/release.properties, or HOMEPIX_RELEASE_PROPS);
// without it a release build is unsigned.
val releaseProps =
    Properties().apply {
        val f =
            file(
                System.getenv("HOMEPIX_RELEASE_PROPS")
                    ?: "${System.getProperty("user.home")}/.config/homepix/release.properties",
            )
        if (f.isFile) f.inputStream().use { load(it) }
    }

android {
    namespace = "app.homedocs"
    compileSdk = 35

    defaultConfig {
        applicationId = "app.homedocs"
        minSdk = 30
        targetSdk = 35
        versionCode = 1
        versionName = "0.1"
    }

    signingConfigs {
        if (releaseProps.containsKey("storeFile")) {
            create("release") {
                storeFile = file(releaseProps.getProperty("storeFile"))
                storePassword = releaseProps.getProperty("storePassword")
                keyAlias = releaseProps.getProperty("keyAlias")
                keyPassword = releaseProps.getProperty("keyPassword")
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }
    buildFeatures { compose = true }
}

dependencies {
    implementation(files("libs/homedocscore.aar"))
    implementation(project(":shell"))
    val bom = platform("androidx.compose:compose-bom:2025.06.00")
    implementation(bom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.browser:browser:1.8.0")
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    testImplementation("junit:junit:4.13.2")
}

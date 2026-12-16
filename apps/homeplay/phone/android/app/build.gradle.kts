// SPDX-License-Identifier: AGPL-3.0-or-later
// HomePlay: an Android app on its own, with no computer and no phone core (ADR 0037). Its look comes from what the
// phone apps share (:shell).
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
    namespace = "app.homeplay"
    compileSdk = 35

    defaultConfig {
        applicationId = "app.homeplay"
        minSdk = 30
        targetSdk = 35
        versionCode = 3
        versionName = "0.3"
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
        isCoreLibraryDesugaringEnabled = true // NewPipeExtractor needs it below Android 13
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }
    buildFeatures { compose = true }
    testOptions { unitTests.isIncludeAndroidResources = true } // for the screen tests
}

// The screen tests need the debug build's empty activity; the release build's tests would be the same ones again
androidComponents { beforeVariants(selector().withBuildType("release")) { it.enableUnitTest = false } }

// The live check talks to YouTube, so it only runs when asked for: ./gradlew test -Plive. The pictures of the screens
// (build/screens/) are only drawn when asked for too: -Pscreens
tasks.withType<Test>().configureEach {
    systemProperty("live", providers.gradleProperty("live").isPresent)
    systemProperty("screens", if (providers.gradleProperty("screens").isPresent) layout.buildDirectory.dir("screens").get().asFile.path else "")
    testLogging { showStandardStreams = true }
}

dependencies {
    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs_nio:2.1.5")
    implementation(project(":shared"))
    implementation(project(":shell"))
    implementation("com.github.TeamNewPipe:NewPipeExtractor:v0.27.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("androidx.media3:media3-exoplayer:1.8.0")
    implementation("androidx.media3:media3-session:1.8.0")
    val bom = platform("androidx.compose:compose-bom:2025.06.00")
    implementation(bom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.10.1")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.15.1")
    testImplementation(bom)
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}

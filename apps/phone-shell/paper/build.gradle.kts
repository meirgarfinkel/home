// SPDX-License-Identifier: AGPL-3.0-or-later
// The design system's paper for native screens on every phone (Compose Multiplatform): its tokens, textures and font
// from packages/design, the sheets of paper and the controls. HomePlay's Android and iPhone apps include it.
import groovy.json.JsonSlurper

plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("com.android.library")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.compose")
}

kotlin {
    androidTarget()
    jvm("desktop") // (the tests and the screen pictures run here)
    iosArm64()
    iosSimulatorArm64()
    jvmToolchain(17)
    applyDefaultHierarchyTemplate()

    sourceSets {
        commonMain {
            kotlin.srcDir(layout.buildDirectory.dir("tokens"))
            dependencies {
                api(compose.runtime)
                api(compose.foundation)
                api(compose.material3)
                api(compose.ui)
                api(compose.components.resources)
            }
        }
        // Drawn with Skia (Skiko) on the iPhone and the computer, with Android's own canvas on Android
        val skikoMain by creating { dependsOn(commonMain.get()) }
        iosMain.get().dependsOn(skikoMain)
        val desktopMain by getting { dependsOn(skikoMain) }
        val desktopTest by getting {
            dependencies {
                implementation(compose.desktop.currentOs)
                implementation("junit:junit:4.13.2")
            }
        }
    }
}

android {
    namespace = "app.home.paper"
    compileSdk = 37
    compileSdkMinor = 2
    defaultConfig { minSdk = 30 }
}

/** The textures and Inter, from packages/design, beside the icons. */
val designFiles =
    tasks.register<Sync>("designFiles") {
        from("icons")
        from("../../../packages/design/android/res/drawable-nodpi") { into("drawable") }
        from("../../../packages/design/android/res/font") { into("font") }
        into(layout.buildDirectory.dir("design"))
    }

compose.resources {
    publicResClass = true
    packageOfResClass = "app.home.paper.resources"
    customDirectory("commonMain", designFiles.map { layout.projectDirectory.dir(it.destinationDir.absolutePath) })
}

/** The JSON files in packages/design/tokens as Kotlin: each theme's values under their CSS names ("color-layer-0"). */
abstract class DesignTokens : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val tokens: DirectoryProperty

    @get:OutputDirectory
    abstract val out: DirectoryProperty

    private fun flat(node: Map<*, *>, path: String = ""): List<Pair<String, String>> {
        node["\$value"]?.let { return listOf(path to it.toString()) }
        return node.filterValues { it is Map<*, *> }.flatMap { (name, child) ->
            val kebab = name.toString().replace(Regex("[A-Z]")) { "-" + it.value.lowercase() }
            flat(child as Map<*, *>, if (path.isEmpty()) kebab else "$path-$kebab")
        }
    }

    @TaskAction
    fun write() {
        val maps =
            listOf("base", "day", "night").joinToString("\n") { theme ->
                val json = JsonSlurper().parse(tokens.file("$theme.json").get().asFile) as Map<*, *>
                val lines = flat(json).joinToString("\n") { (name, value) -> "        \"$name\" to \"\"\"$value\"\"\"," }
                "    val $theme = mapOf(\n$lines\n    )"
            }
        val file = out.file("app/home/paper/Tokens.kt").get().asFile
        file.parentFile.mkdirs()
        file.writeText("package app.home.paper\n\ninternal object Tokens {\n$maps\n}\n")
    }
}

val designTokens =
    tasks.register<DesignTokens>("designTokens") {
        tokens.set(file("../../../packages/design/tokens"))
        out.set(layout.buildDirectory.dir("tokens"))
    }
tasks.matching { it.name.startsWith("compile") && it.name.contains("Kotlin") }.configureEach { dependsOn(designTokens) }

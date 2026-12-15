// SPDX-License-Identifier: AGPL-3.0-or-later
// What the phone apps share on Android: giving the core the network, the page in a web view, the first run's screen,
// and the design system for native screens (its tokens, textures and font from packages/design, and the paper
// controls). Each app includes this module from its own Gradle project (settings.gradle.kts); the core itself (Go)
// is each app's, so nothing here names it.
import groovy.json.JsonSlurper

plugins {
    id("com.android.library")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "app.home.shell"
    compileSdk = 35
    defaultConfig { minSdk = 30 }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }
    buildFeatures { compose = true }
    sourceSets["main"].res.srcDir("../../../packages/design/android/res") // (the paper textures and Inter)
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
        val file = out.file("app/home/shell/Tokens.kt").get().asFile
        file.parentFile.mkdirs()
        file.writeText("package app.home.shell\n\ninternal object Tokens {\n$maps\n}\n")
    }
}

val designTokens =
    tasks.register<DesignTokens>("designTokens") { tokens.set(file("../../../packages/design/tokens")) }
androidComponents { onVariants { it.sources.java?.addGeneratedSourceDirectory(designTokens, DesignTokens::out) } }

dependencies {
    val bom = platform("androidx.compose:compose-bom:2025.06.00")
    implementation(bom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.10.1")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303") // (Android's own org.json is only a stub in unit tests)
}

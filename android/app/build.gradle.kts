import java.util.Properties
import org.gradle.api.tasks.Sync

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

val localProps = Properties().apply {
    val f = rootProject.file("local.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}
val buildPythonPath: String = (
    localProps.getProperty("buildPython")
        ?: System.getenv("BPI_BUILD_PYTHON")
        ?: project.findProperty("buildPython") as String?
    )?.trim()?.ifEmpty { null }
    ?: error(
        "No Python 3.12 executable configured for Chaquopy. Set `buildPython=/path/to/python3.12` " +
            "in android/local.properties or export BPI_BUILD_PYTHON."
    )

val backendSource = rootProject.file("../backend/app")
val frontendDist = rootProject.file("../frontend/dist")

val syncBackendPython = tasks.register<Sync>("syncBackendPython") {
    from(backendSource) {
        exclude("**/__pycache__/**", "**/*.pyc")
    }
    into(layout.projectDirectory.dir("src/main/python/app"))
}

val syncFrontendAssets = tasks.register<Sync>("syncFrontendAssets") {
    from(frontendDist)
    into(layout.projectDirectory.dir("src/main/assets/frontend"))
}

tasks.named("preBuild") {
    dependsOn(syncBackendPython, syncFrontendAssets)
}

tasks.configureEach {
    if (name.contains("Python") && (name.startsWith("merge") || name.startsWith("generate"))) {
        dependsOn(syncBackendPython)
    }
    if (name.startsWith("merge") && name.endsWith("Assets")) {
        dependsOn(syncFrontendAssets)
    }
}

val keystoreProps = Properties().apply {
    val f = rootProject.file("keystore.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "com.bpi.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.bpi.app"
        minSdk = 24
        targetSdk = 35
        versionCode = 3
        versionName = "1.0.2"
        ndk {
            abiFilters += listOf("arm64-v8a", "x86_64")
        }
    }

    signingConfigs {
        if (keystoreProps.getProperty("storeFile") != null) {
            create("release") {
                storeFile = file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            isDebuggable = false
            signingConfig = signingConfigs.findByName("release")
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

chaquopy {
    defaultConfig {
        version = "3.12"
        buildPython(buildPythonPath)
        pip {
            install("fastapi==0.103.2")
            install("pydantic==1.10.24")
            install("uvicorn==0.30.6")
            install("SQLAlchemy==2.0.43")
            install("openpyxl==3.1.5")
            install("Pillow==11.0.0")
            install("python-multipart==0.0.20")
            install("httpx==0.27.2")
        }
    }
}

dependencies {
    implementation("androidx.core:core:1.13.1")
    implementation("androidx.webkit:webkit:1.12.1")
    implementation("cz.adaptech.tesseract4android:tesseract4android:4.9.0")
}

plugins {
    alias(libs.plugins.android)
    alias(libs.plugins.compose)
}

// Only nightlies are numbered by the build that made them.
val build = providers.environmentVariable("BUILD_NUMBER").orNull?.toInt() ?: 1
val nightlyKey: String? = providers.environmentVariable("NIGHTLY_KEYSTORE").orNull

android {
    namespace = "io.github.iamryan_create.mobidiag"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }
    defaultConfig {
        applicationId = "io.github.iamryan_create.mobidiag"
        minSdk = 26
        targetSdk = 37
        // F-Droid reads these two lines without running Gradle: 1.2.3 is 10203. Each code has its text in fastlane/.
        versionCode = 10200
        versionName = "1.2.0"
        manifestPlaceholders["label"] = "mobidiag"
    }
    signingConfigs {
        if (nightlyKey != null) {
            create("nightly") {
                storeFile = file(nightlyKey)
                storePassword = providers.environmentVariable("NIGHTLY_PASSWORD").get()
                keyAlias = "nightly"
                keyPassword = storePassword
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            // Depends on where the build runs, and F-Droid compares its own build with the published file.
            vcsInfo.include = false
        }
        // The same as a release, to try out beside it. Signed with a key of its own.
        create("nightly") {
            initWith(getByName("release"))
            applicationIdSuffix = ".nightly"
            versionNameSuffix = ".nightly.$build"
            manifestPlaceholders["label"] = "mobidiag beta"
            signingConfig = signingConfigs.getByName(if (nightlyKey != null) "nightly" else "debug")
        }
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    // The list of dependencies that AGP signs with a key of Google cannot be read or reproduced by others.
    dependenciesInfo {
        includeInApk = false
        includeInBundle = false
    }
    testOptions.unitTests.isIncludeAndroidResources = true
}

androidComponents {
    onVariants(selector().withBuildType("nightly")) { variant ->
        variant.outputs.forEach { it.versionCode.set(build) }
    }
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.material3)
    implementation(libs.activity.compose)
    debugImplementation(libs.compose.test.manifest)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.test)
    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
}

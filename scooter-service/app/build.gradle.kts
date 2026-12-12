plugins {
    id("com.android.application")
    id("com.google.protobuf")
}

android {
    namespace = "com.olaha.service"
    compileSdk = 37
    buildFeatures {
        buildConfig = true
    }

    defaultConfig {
        applicationId = "com.olaha.telemetry"
        minSdk = 29
        targetSdk = 35
        versionCode = 9
        versionName = "0.3.7"
    }

    signingConfigs {
        create("release") {
            val keystorePath = System.getenv("OLA_RELEASE_KEYSTORE")
            if (!keystorePath.isNullOrBlank()) {
                storeFile = file(keystorePath)
                storePassword = System.getenv("OLA_RELEASE_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("OLA_RELEASE_KEY_ALIAS")
                keyPassword = System.getenv("OLA_RELEASE_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("release")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_11)
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.19.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2")
    implementation("com.google.protobuf:protobuf-javalite:4.36.2")
    implementation("com.google.protobuf:protobuf-kotlin-lite:4.36.2")
    implementation("io.grpc:grpc-okhttp:1.85.1")
    implementation("io.grpc:grpc-protobuf-lite:1.85.1")
    implementation("io.grpc:grpc-stub:1.85.1")
    implementation("io.grpc:grpc-kotlin-stub:1.5.0")
    implementation("com.google.zxing:core:3.5.3")
}

protobuf {
    protoc { artifact = "com.google.protobuf:protoc:4.36.2" }
    plugins {
        create("grpc") { artifact = "io.grpc:protoc-gen-grpc-java:1.85.1" }
        create("grpckotlin") {
            artifact = "io.grpc:protoc-gen-grpc-kotlin:1.5.0:jdk8@jar"
        }
    }
    generateProtoTasks {
        all().forEach { task ->
            task.plugins {
                create("grpc") { option("lite") }
                create("grpckotlin") { option("lite") }
            }
            task.builtins {
                create("java") { option("lite") }
                create("kotlin") { option("lite") }
            }
        }
    }
}

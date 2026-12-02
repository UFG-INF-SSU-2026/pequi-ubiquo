plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "br.ufg.towerai"
    compileSdk = 36

    defaultConfig {
        applicationId = "br.ufg.towerai.finalapp"
        minSdk = 29
        targetSdk = 36
        versionCode = 7
        versionName = rootProject.projectDir.parentFile.resolve("release/versao.txt").readText().trim()
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    buildFeatures {
        compose = true
    }
    packaging {
        // Android uses DEX rather than the JAR lookup indexes bundled by Netty.
        resources.excludes.add("META-INF/INDEX.LIST")
        resources.merges.add("META-INF/io.netty.versions.properties")
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.ui)
    implementation("com.rabbitmq:amqp-client:5.27.0")
    implementation("org.bouncycastle:bcpkix-jdk18on:1.83")
    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
}

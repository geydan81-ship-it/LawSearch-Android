pluginManagement {
    repositories {
        // 阿里云镜像只在本机（非 CI）使用；GitHub Actions 上阿里云会返回 502（尤其 KSP 插件），
        // 因此 CI 一律直连 Google / Maven Central / Gradle Plugin Portal。
        if (System.getenv("CI") != "true") {
            maven("https://maven.aliyun.com/repository/gradle-plugin")
            maven("https://maven.aliyun.com/repository/google")
            maven("https://maven.aliyun.com/repository/public")
        }
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        if (System.getenv("CI") != "true") {
            maven("https://maven.aliyun.com/repository/google")
            maven("https://maven.aliyun.com/repository/public")
        }
        google()
        mavenCentral()
        // JitPack：保留给其它 git 来源依赖备用
        maven("https://jitpack.io")
    }
}

rootProject.name = "LawSearchGlass"
include(":app")

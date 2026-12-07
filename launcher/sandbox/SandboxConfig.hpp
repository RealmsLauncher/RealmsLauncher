// SPDX-License-Identifier: GPL-3.0-only
#pragma once

#include <QString>
#include <QStringList>

/**
 * Configuration for a single sandboxed launch.
 * Paths listed here are the only ones the game process should be able to touch
 * (plus a small set of system paths required for a working JVM / Minecraft).
 */
struct SandboxConfig {
    bool enabled = false;

    // Required
    QString instancePath;          // instance root (read/write)
    QString javaHome;              // JRE/JDK root (read)
    QString nativesPath;           // extracted natives (read/write)
    QStringList classpathEntries;  // jars on the classpath (read)

    // Optional extra grants the user explicitly allowed
    QStringList extraReadPaths;
    QStringList extraReadWritePaths;

    // Working directory for the process (usually instancePath)
    QString workingDirectory;

    // Executable + arguments that will actually be started
    QString program;
    QStringList arguments;
};

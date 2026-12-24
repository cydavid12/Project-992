// swift-tools-version: 5.9
// Mac target of Project 992. P992Host is portable and also builds on Linux; Project992 is macOS only.
import PackageDescription

var targets: [Target] = [
    .target(name: "P992Host",
            dependencies: [.product(name: "P992Core", package: "P992")]),
    .executableTarget(name: "p992-import", dependencies: ["P992Host", .product(name: "P992Core", package: "P992")]),
    .testTarget(name: "P992HostTests", dependencies: ["P992Host", .product(name: "P992Core", package: "P992")]),
]
var products: [Product] = [.executable(name: "p992-import", targets: ["p992-import"])]

#if os(macOS)
// Shaders and media are placed in place by build.sh, so no SwiftPM resource bundle is needed.
// P992Mac holds what the app and the screen saver share: players, compositor and the stage that joins them.
targets.append(.target(
    name: "P992Mac",
    dependencies: ["P992Host", .product(name: "P992Core", package: "P992")],
    linkerSettings: [
        .linkedFramework("AppKit"), .linkedFramework("AVFoundation"), .linkedFramework("CoreMedia"), .linkedFramework("CoreVideo"),
        .linkedFramework("Metal"), .linkedFramework("QuartzCore"),
    ]))
// Put into a .saver bundle by build-saver.sh.
targets.append(.target(
    name: "P992Saver",
    dependencies: ["P992Mac", "P992Host", .product(name: "P992Core", package: "P992")],
    linkerSettings: [.linkedFramework("AppKit"), .linkedFramework("ScreenSaver")]))
products.append(.library(name: "P992Saver", type: .dynamic, targets: ["P992Saver"]))
targets.append(.executableTarget(
    name: "Project992",
    dependencies: ["P992Mac", "P992Host", .product(name: "P992Core", package: "P992")],
    linkerSettings: [
        .linkedFramework("AppKit"), .linkedFramework("SwiftUI"), .linkedFramework("AVFoundation"),
        .linkedFramework("CoreMedia"), .linkedFramework("CoreVideo"), .linkedFramework("Metal"),
        .linkedFramework("QuartzCore"), .linkedFramework("IOKit"), .linkedFramework("ServiceManagement"),
        .linkedFramework("Carbon"), .linkedFramework("AppIntents"), .linkedFramework("ImageIO"),
    ]))
products.append(.executable(name: "Project992", targets: ["Project992"]))
#endif

let package = Package(
    name: "Project992Mac",
    platforms: [.macOS(.v14)],
    products: products,
    dependencies: [.package(name: "P992", path: "..")],
    targets: targets,
    swiftLanguageVersions: [.v5]
)

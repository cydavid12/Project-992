// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "P992Core",
    platforms: [.macOS(.v14)],
    products: [
        .library(name: "P992Core", targets: ["P992Core"])
    ],
    targets: [
        .target(name: "P992Core", path: "Sources/P992Core", exclude: ["API.md"]),
        .testTarget(
            name: "P992CoreTests",
            dependencies: ["P992Core"],
            path: "Tests/P992CoreTests",
            resources: [.copy("Fixtures")]
        ),
    ]
)

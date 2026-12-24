import XCTest
@testable import P992Core

final class ScheduleTests: XCTestCase {
    let schedule = RouteSchedule()

    func testEveryMinuteAndBoundary() {
        for minute in 0..<1440 {
            let p = schedule.position(at: instant(2027, 1, 15, minute / 60, minute % 60), timeZone: utc)
            XCTAssertEqual(p.slot, minute / 144)
            XCTAssertEqual(p.secondsUntilTransition, Double((minute / 144 + 1) * 144 - minute) * 60, accuracy: 1e-4)
        }
        for slot in 0..<10 {
            let before = schedule.position(at: instant(2027, 1, 15, 0, slot * 144, -1), timeZone: utc)
            XCTAssertEqual(before.slot, (slot + 9) % 10)
            XCTAssertEqual(before.nextLocationID, schedule.order[slot])
            XCTAssertEqual(before.secondsUntilTransition, 1, accuracy: 1e-4)
            XCTAssertEqual(before.tunnel.phase, .emerging)
        }
        let late = schedule.position(at: instant(2027, 1, 15, 23, 59, 59), timeZone: utc)
        XCTAssertEqual([late.locationID, late.nextLocationID], ["tokyo", "nocturne"])
        XCTAssertEqual(schedule.position(at: instant(2027, 1, 15, 20, 0), timeZone: utc).locationID, "new-york")
        XCTAssertEqual(schedule.position(at: instant(2027, 1, 15, 21, 36), timeZone: utc).locationID, "tokyo")
    }

    /// Walks real time across each change and compares the forecast with what the clock then says.
    func testDaylightSavingForecastMatchesClock() {
        let nights = [(instant(2027, 3, 13, 22, 0, 0, newYork), newYork), (instant(2027, 11, 6, 22, 0, 0, newYork), newYork),
                      (instant(2027, 3, 27, 22, 0, 0, berlin), berlin), (instant(2027, 10, 30, 22, 0, 0, berlin), berlin)]
        for (start, zone) in nights {
            for minute in 0..<(12 * 60) {
                let p = schedule.position(at: start.addingTimeInterval(Double(minute) * 60 + 0.5), timeZone: zone)
                XCTAssertEqual(schedule.position(at: p.transitionDate.addingTimeInterval(-0.01), timeZone: zone).locationID, p.locationID)
                XCTAssertEqual(schedule.position(at: p.transitionDate.addingTimeInterval(0.01), timeZone: zone).locationID, p.nextLocationID)
            }
        }
        // New York 2027-03-14: 02:00 becomes 03:00, straight from Nocturne into Norway.
        let spring = schedule.position(at: instant(2027, 3, 14, 1, 30, 0, newYork), timeZone: newYork)
        XCTAssertEqual(spring.transitionKind, .clockChange)
        XCTAssertEqual(spring.secondsUntilTransition, 1800, accuracy: 1e-3)
        // Berlin 2027-10-31: 03:00 becomes 02:00, from Norway back to Nocturne.
        let autumn = schedule.position(at: instant(2027, 10, 31, 1, 59, 0, berlin).addingTimeInterval(30 * 60), timeZone: berlin)
        XCTAssertEqual([autumn.locationID, autumn.nextLocationID], ["norway", "nocturne"])
        XCTAssertEqual(autumn.transitionKind, .clockChange)
    }

    func testUnplayablePlacesAreSkippedUnderTheirOwnNames() {
        let playable: Set<String> = ["nocturne", "norway", "dubai"]
        let p = schedule.position(at: instant(2027, 1, 15, 20, 0), timeZone: utc, playable: playable)
        XCTAssertEqual([p.scheduledLocationID, p.locationID, p.nextLocationID], ["new-york", "nocturne", "norway"])
        XCTAssertTrue(p.isSubstitute)
        XCTAssertEqual(p.transitionDate, instant(2027, 1, 16, 2, 24))
        let only = schedule.position(at: instant(2027, 1, 15, 20, 0), timeZone: utc, playable: ["tokyo"])
        XCTAssertEqual(only.locationID, "tokyo")
        XCTAssertEqual(only.secondsUntilTransition, .infinity)
        XCTAssertEqual(only.tunnel.phase, .open)
        XCTAssertEqual(schedule.position(at: instant(2027, 1, 15, 20, 0), timeZone: utc, playable: []).locationID, "new-york")
    }

    func testClockMonitor() {
        var monitor = ClockMonitor()
        func see(_ date: Date, _ up: Double, _ zone: TimeZone = utc) -> ResyncAction {
            monitor.observe(wall: date, uptime: up, position: schedule.position(at: date, timeZone: zone))
        }
        let t = instant(2027, 1, 15, 2, 23, 58)
        XCTAssertEqual(see(t, 0), .steady)
        XCTAssertEqual(see(t.addingTimeInterval(1), 1), .steady)
        XCTAssertEqual(see(t.addingTimeInterval(3), 3), .steady, "announced boundary")
        XCTAssertEqual(see(t.addingTimeInterval(63), 63), .resume(elapsed: 60), "short sleep")
        XCTAssertEqual(see(t.addingTimeInterval(20_063), 20_063), .fadeToCurrent(elapsed: 20_000), "long sleep")
        XCTAssertEqual(see(t.addingTimeInterval(20_064), 20_064, TimeZone(identifier: "Asia/Tokyo")!), .fadeToCurrent(elapsed: 1), "time zone")
        XCTAssertEqual(see(t, 20_065), .fadeToCurrent(elapsed: 1), "clock set back")
    }

    func testDaylight() {
        let lat = Catalog.standard.location("norway")!.latitude
        func band(_ month: Int, _ hour: Double) -> LightBand {
            Daylight.lightBand(elevation: Daylight.solarElevation(date: CivilDate(year: 2027, month: month, day: 21), secondOfDay: hour * 3600,
                                                                  latitude: lat, daylightSavingOffset: 0))
        }
        XCTAssertEqual(band(6, 12), .day)
        XCTAssertEqual(band(6, 0), .twilight)
        XCTAssertEqual(band(12, 0), .night)
        XCTAssertEqual(band(12, 12), .golden)
    }
}

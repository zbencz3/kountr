import Testing
import Foundation
@testable import Kount

@Suite("CSVService edge cases")
struct CSVServiceEdgeCaseTests {
    private func parse(_ csv: String) throws -> [CSVImportResult] {
        try CSVService.import(data: Data(csv.utf8))
    }

    private func importError(_ csv: String) -> CSVService.ImportError? {
        do {
            _ = try parse(csv)
            return nil
        } catch {
            return error as? CSVService.ImportError
        }
    }

    @Test("Empty input and header-only input are reported as empty")
    func emptyInput() {
        for csv in ["", "\n\n", "name,timestamp\n"] {
            guard case .empty = importError(csv) else {
                Issue.record("Expected .empty for \(csv.debugDescription)")
                continue
            }
        }
    }

    @Test("An unparseable date reports the line number in the file")
    func invalidDateReportsLine() {
        let csv = """
        name,timestamp
        Coffee,2026-01-01T10:00:00Z
        Coffee,yesterday afternoon
        """
        guard case .invalidRow(let line) = importError(csv) else {
            Issue.record("Expected .invalidRow")
            return
        }
        #expect(line == 3)
    }

    @Test("Doubled quotes inside a quoted field become one quote")
    func escapedQuotes() throws {
        let parsed = try parse("name,timestamp\n\"The \"\"big\"\" one\",2026-01-01T10:00:00Z\n")
        #expect(parsed.first?.name == "The \"big\" one")
    }

    @Test("Windows line endings are accepted")
    func crlf() {
        // Known bug: a CRLF file is rejected as empty. Remove `withKnownIssue` when fixed.
        withKnownIssue("CSV import rejects files with Windows line endings") {
            let parsed = try parse("name,timestamp\r\nCoffee,2026-01-01T10:00:00Z\r\nRun,2026-01-01T11:00:00Z\r\n")
            #expect(parsed.map(\.name) == ["Coffee", "Run"])
            #expect(parsed.allSatisfy { $0.timestamps.count == 1 })
        }
    }

    @Test("Header names are case-insensitive and accept the short forms")
    func headerVariants() throws {
        let parsed = try parse("Name, Subtitle ,ICON,Color,Date\nCoffee,am,cup.and.saucer.fill,#FF9500,2026-01-01T10:00:00Z\n")
        let coffee = try #require(parsed.first)
        #expect(coffee.subtitle == "am")
        #expect(coffee.iconName == "cup.and.saucer.fill")
        #expect(coffee.colorHex == "#FF9500")
        #expect(coffee.timestamps.count == 1)
    }

    @Test("Rows without a name are skipped; rows without a timestamp keep the event")
    func sparseRows() throws {
        let parsed = try parse("name,timestamp\n,2026-01-01T10:00:00Z\nIdle,\n")
        #expect(parsed.map(\.name) == ["Idle"])
        #expect(parsed[0].timestamps.isEmpty)
    }

    @Test("Timestamps with and without fractional seconds both parse")
    func fractionalSeconds() throws {
        let parsed = try parse("name,timestamp\nA,2026-01-01T10:00:00Z\nA,2026-01-01T10:00:00.250Z\n")
        let stamps = try #require(parsed.first?.timestamps)
        #expect(stamps.count == 2)
        #expect(abs(stamps[1].timeIntervalSince(stamps[0]) - 0.25) < 0.001)
    }

    @Test("Results are sorted by name")
    func sortedByName() throws {
        let parsed = try parse("name\nZebra\nApple\nMango\n")
        #expect(parsed.map(\.name) == ["Apple", "Mango", "Zebra"])
    }

    @Test("Export keeps an event with no occurrences, and it survives a round trip")
    func exportEventWithoutOccurrences() throws {
        let event = TrackedEvent(name: "Idle", subtitle: "nothing yet", iconName: "moon.fill", colorHex: "#5856D6")

        let parsed = try CSVService.import(data: CSVService.export(events: [event]))

        #expect(parsed == [CSVImportResult(name: "Idle", subtitle: "nothing yet", iconName: "moon.fill", colorHex: "#5856D6", timestamps: [])])
    }

    @Test("Export orders events by sort order and occurrences by time")
    func exportOrdering() {
        let second = TrackedEvent(name: "Second", sortOrder: 1)
        let first = TrackedEvent(name: "First", sortOrder: 0)
        first.appendOccurrence(Occurrence(timestamp: Date(timeIntervalSince1970: 1_700_100_000), event: first))
        first.appendOccurrence(Occurrence(timestamp: Date(timeIntervalSince1970: 1_700_000_000), event: first))

        let lines = String(decoding: CSVService.export(events: [second, first]), as: UTF8.self)
            .split(separator: "\n").map(String.init)

        #expect(lines.count == 4)
        #expect(lines[1].hasPrefix("First") && lines[2].hasPrefix("First") && lines[3].hasPrefix("Second"))
        #expect(lines[1] < lines[2])
    }

    @Test("Names with quotes, commas and line breaks survive a round trip")
    func roundTripAwkwardNames() throws {
        let name = "Coffee, \"double\"\nshot"
        let event = TrackedEvent(name: name)
        event.appendOccurrence(Occurrence(timestamp: Date(timeIntervalSince1970: 1_700_000_000), event: event))

        let parsed = try CSVService.import(data: CSVService.export(events: [event]))

        #expect(parsed.map(\.name) == [name])
        #expect(parsed.first?.timestamps.count == 1)
    }
}

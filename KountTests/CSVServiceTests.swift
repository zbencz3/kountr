import Testing
import Foundation
import SwiftData
@testable import Kount

@Suite("CSVService")
struct CSVServiceTests {
    private func makeContext() throws -> ModelContext {
        let config = ModelConfiguration(isStoredInMemoryOnly: true)
        let container = try ModelContainer(for: TrackedEvent.self, Occurrence.self, configurations: config)
        return ModelContext(container)
    }

    @Test("Export writes a header and one row per occurrence")
    func exportShape() throws {
        let context = try makeContext()
        let event = TrackedEvent(name: "Coffee", iconName: "cup.and.saucer.fill", colorHex: "#FF9500")
        context.insert(event)
        let t1 = Date(timeIntervalSince1970: 1_700_000_000)
        let t2 = Date(timeIntervalSince1970: 1_700_100_000)
        event.occurrences.append(Occurrence(timestamp: t1, event: event))
        event.occurrences.append(Occurrence(timestamp: t2, event: event))

        let data = CSVService.export(events: [event])
        let text = String(decoding: data, as: UTF8.self)
        let lines = text.split(separator: "\n")
        #expect(lines.count == 3)
        #expect(lines[0].hasPrefix("event_name"))
        #expect(lines[1].hasPrefix("Coffee"))
    }

    @Test("Export quotes fields containing commas")
    func exportQuoting() throws {
        let event = TrackedEvent(name: "Coffee, espresso", iconName: "cup.and.saucer.fill", colorHex: "#FF9500")
        event.occurrences.append(Occurrence(timestamp: Date(timeIntervalSince1970: 1_700_000_000), event: event))
        let text = String(decoding: CSVService.export(events: [event]), as: UTF8.self)
        #expect(text.contains("\"Coffee, espresso\""))
    }

    @Test("Import accepts event_name + timestamp rows")
    func importBasic() throws {
        let csv = """
        event_name,event_icon,event_color,occurrence_timestamp
        Coffee,cup.and.saucer.fill,#FF9500,2026-01-01T10:00:00Z
        Coffee,cup.and.saucer.fill,#FF9500,2026-01-02T10:00:00Z
        Run,figure.run,#34C759,2026-01-01T08:00:00Z
        """
        let parsed = try CSVService.import(data: Data(csv.utf8))
        #expect(parsed.count == 2)
        let coffee = parsed.first { $0.name == "Coffee" }
        #expect(coffee?.timestamps.count == 2)
        #expect(coffee?.iconName == "cup.and.saucer.fill")
    }

    @Test("Import strips UTF-8 BOM")
    func importBOM() throws {
        let csv = "\u{FEFF}name,timestamp\nCoffee,2026-01-01T10:00:00Z\n"
        let parsed = try CSVService.import(data: Data(csv.utf8))
        #expect(parsed.first?.name == "Coffee")
    }

    @Test("Import throws on missing name column")
    func importMissingName() {
        let csv = "timestamp\n2026-01-01T10:00:00Z\n"
        #expect(throws: CSVService.ImportError.self) {
            _ = try CSVService.import(data: Data(csv.utf8))
        }
    }

    @Test("Round trip preserves event and timestamps")
    func roundTrip() throws {
        let event = TrackedEvent(name: "Coffee", iconName: "cup.and.saucer.fill", colorHex: "#FF9500")
        let t1 = Date(timeIntervalSince1970: 1_700_000_000)
        event.occurrences.append(Occurrence(timestamp: t1, event: event))

        let exported = CSVService.export(events: [event])
        let parsed = try CSVService.import(data: exported)
        #expect(parsed.count == 1)
        #expect(parsed[0].name == "Coffee")
        #expect(parsed[0].iconName == "cup.and.saucer.fill")
        #expect(parsed[0].timestamps.count == 1)
        #expect(abs((parsed[0].timestamps.first?.timeIntervalSince1970 ?? 0) - t1.timeIntervalSince1970) < 1)
    }

    @Test("Import tolerates quoted fields with commas")
    func importQuoted() throws {
        let csv = """
        name,timestamp
        "Coffee, espresso",2026-01-01T10:00:00Z
        """
        let parsed = try CSVService.import(data: Data(csv.utf8))
        #expect(parsed.first?.name == "Coffee, espresso")
    }
}

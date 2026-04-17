import WidgetKit
import SwiftUI

@main
struct KountWidgetBundle: WidgetBundle {
    var body: some Widget {
        KountSingleWidget()
        KountMultiWidget()
        KountrLiveActivity()
    }
}

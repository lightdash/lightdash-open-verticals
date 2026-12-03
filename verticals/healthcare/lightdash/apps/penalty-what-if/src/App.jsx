import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { WhatIf } from './whatif/WhatIf';

function App() {
    return (
        <div className="wi">
            <div className="wi-frame" data-screenshot-bounds>
                <header className="wi-header">
                    <p className="wi-kicker">Medicare's readmissions penalty, worked out live</p>
                    <h1>What if it had fewer readmissions?</h1>
                    <p className="wi-intro">
                        Medicare cuts a hospital's payments for a whole year when too many of its patients come back within 30 days.
                        Pick a hospital, then move its six faders, one per condition CMS measures, and watch the cut recalculate with
                        CMS's own formula against what the hospital was actually charged.
                    </p>
                </header>
                <ErrorBoundary>
                    <WhatIf />
                </ErrorBoundary>
                <footer className="wi-footer">
                    <p>
                        Source: CMS Hospital Readmissions Reduction Program supplemental data file, newest fiscal year, and CMS
                        Medicare Inpatient Hospitals by Provider for the dollar figures. CMS data is in the public domain. The
                        formula here reproduces CMS's published payment adjustment factor for every hospital in the programme.
                    </p>
                    <p className="wi-made"><span className="wi-ld" aria-hidden="true" /> Built in Lightdash on the US Hospitals semantic layer</p>
                </footer>
            </div>
        </div>
    );
}

export default App;

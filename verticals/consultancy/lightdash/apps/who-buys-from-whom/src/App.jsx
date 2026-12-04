import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { Flow } from './flow/Flow';
import './flow/flow.css';

function App() {
    return (
        <div className="wb">
            <div className="wb-frame" data-screenshot-bounds>
                <ErrorBoundary>
                    <Flow />
                </ErrorBoundary>
                <footer className="wb-footer">
                    Federal contract obligations (money committed, not yet paid) under the four consulting industry codes, by
                    federal year (October to September), from USAspending.gov, which is in the public domain. Contractors are
                    found among the 30 largest in each industry each year; a firm in the showcase, such as Booz Allen or Deloitte,
                    is counted across all its companies. Shipbuilders and defence firms appear because contracting officers filed
                    their work under engineering.{' '}
                    <span className="wb-ld">Live from the Lightdash semantic layer</span>
                </footer>
            </div>
        </div>
    );
}

export default App;

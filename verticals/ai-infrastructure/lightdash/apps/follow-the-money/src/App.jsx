import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { Money } from './money/Money';
import './money/money.css';

function App() {
    return (
        <div className="fm">
            <div className="fm-frame">
                <ErrorBoundary>
                    <Money />
                </ErrorBoundary>
                <footer className="fm-footer">
                    Hover any stream for its value. Capital spending is cash paid for property and equipment by Microsoft, Amazon,
                    Alphabet, Meta, Oracle and CoreWeave, from their SEC filings, in the calendar quarter holding each fiscal
                    quarter's midpoint. The AI chips are Epoch AI's estimate of the value of chips sold by each designer, split
                    between buyers by the computing power each bought (CC BY 4.0). Taiwan's figures are every product's revenue,
                    reported monthly to the Taiwan Stock Exchange; who paid them is not reported, so they are not traced to a chip.{' '}
                    <span className="fm-ld">Live from the Lightdash semantic layer</span>
                </footer>
            </div>
        </div>
    );
}

export default App;

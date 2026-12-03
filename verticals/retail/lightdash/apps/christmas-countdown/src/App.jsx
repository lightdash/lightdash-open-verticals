import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { Countdown } from './countdown/Countdown';

function App() {
    return (
        <div className="cd">
            <div className="cd-frame">
                <header className="cd-header">
                    <p className="cd-label">Daily card spending, every Christmas since 2020</p>
                    <h1>The Christmas countdown</h1>
                    <p className="cd-intro">
                        Pick something people spend on, then move through the days from 1 November to 6 January. See how
                        this Christmas is running against every Christmas since 2020, and whether the peak came on Black
                        Friday or in the last days before Christmas.
                    </p>
                </header>
                <ErrorBoundary>
                    <Countdown />
                </ErrorBoundary>
                <footer className="cd-footer">
                    Spending per Revolut account, as an average of the seven days ending on each day, compared with an average
                    day in the October before. Revolut customers are younger and more urban than the UK as a whole, and the
                    figures are not adjusted for inflation. Betting is left out. Updated about every two weeks, a few weeks
                    behind. Source: Revolut, via the Office for National Statistics, UK spending on Revolut debit cards.
                    Contains public sector information licensed under the Open Government Licence v3.0.
                </footer>
            </div>
        </div>
    );
}

export default App;

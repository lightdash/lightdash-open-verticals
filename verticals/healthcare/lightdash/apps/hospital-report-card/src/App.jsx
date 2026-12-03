import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { ReportCard } from './card/ReportCard';

function App() {
    return (
        <div className="rc">
            <div className="rc-frame" data-screenshot-bounds>
                <ErrorBoundary>
                    <ReportCard />
                </ErrorBoundary>
            </div>
        </div>
    );
}

export default App;

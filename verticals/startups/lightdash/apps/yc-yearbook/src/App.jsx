import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { Yearbook } from './yearbook/Yearbook';

function App() {
    return (
        <div className="yb">
            <div className="yb-frame" data-screenshot-bounds>
                <ErrorBoundary>
                    <Yearbook />
                </ErrorBoundary>
            </div>
        </div>
    );
}

export default App;

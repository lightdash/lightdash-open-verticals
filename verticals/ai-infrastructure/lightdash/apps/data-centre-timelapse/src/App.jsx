import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { Timelapse } from './timelapse/Timelapse';
import './timelapse/timelapse.css';

function App() {
    return (
        <div className="tl">
            <ErrorBoundary>
                <Timelapse />
            </ErrorBoundary>
        </div>
    );
}

export default App;

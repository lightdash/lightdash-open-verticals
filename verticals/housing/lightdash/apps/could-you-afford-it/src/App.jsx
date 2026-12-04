import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { Afford } from './afford/Afford';
import './afford/afford.css';

function App() {
    return (
        <div className="af">
            <ErrorBoundary>
                <Afford />
            </ErrorBoundary>
        </div>
    );
}

export default App;

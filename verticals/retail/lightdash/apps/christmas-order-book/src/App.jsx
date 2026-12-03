import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { Book } from './book/Book';

function App() {
    return (
        <div className="book">
            <div className="book-frame">
                <header className="book-header">
                    <p className="book-label">A gift wholesaler's ledger, 2010 and 2011</p>
                    <h1>The Christmas order book</h1>
                    <p className="book-intro">
                        You run a gift shop. Pick something to stock for Christmas, choose the week you order it,
                        and see how many other shops beat you to it.
                    </p>
                </header>
                <ErrorBoundary>
                    <Book />
                </ErrorBoundary>
                <footer className="book-footer">
                    Real orders placed with one UK online giftware retailer between 3 September and 9 December in 2010
                    and 2011. Most of its customers were shops. This is history, not today. Customers without an
                    account are counted in units sold but not as shops. Source: Chen, D. (2012). Online Retail II.
                    UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. Licensed under CC BY 4.0.
                </footer>
            </div>
        </div>
    );
}

export default App;

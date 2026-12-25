import { Link } from 'react-router-dom';
import { Card } from '../components/Card';

export const PrivacyPolicy = () => {
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-12 px-4">
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white">Privacy Policy</h1>
          <Link to="/" className="text-sm text-blue-600 dark:text-blue-400 hover:underline">
            Back to app
          </Link>
        </div>

        <Card className="space-y-4 text-sm text-gray-700 dark:text-gray-300 leading-relaxed">
          <p className="text-xs text-gray-500">Draft policy — please review and add your contact email before publishing.</p>

          <section>
            <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-1">1. What We Collect</h2>
            <p>
              We store your name, email address, hashed password, and the support chat messages you send so
              our support team and AI assistant can help you and display your chat history.
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-1">2. AI Processing (Google Gemini)</h2>
            <p>
              When AI handling is active, your chat messages and recent conversation context are sent to
              the Google Gemini API solely to generate support replies. Do not share passwords, payment card
              details, or sensitive personal secrets in chat.
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-1">3. Data Sharing & Tracking</h2>
            <p>
              We do not sell your personal information and we do not run third-party ad trackers or analytics pixels.
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-1">4. Retention & Deletion</h2>
            <p>
              Your account and conversations remain stored until you delete them. You can permanently delete
              your account and all associated chat history at any time from your dashboard.
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-1">5. Contact</h2>
            <p>
              For privacy or security questions, contact the site administrator (update with your support email).
            </p>
          </section>
        </Card>
      </div>
    </div>
  );
};

export const TermsOfService = () => {
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-12 px-4">
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white">Terms of Service</h1>
          <Link to="/" className="text-sm text-blue-600 dark:text-blue-400 hover:underline">
            Back to app
          </Link>
        </div>

        <Card className="space-y-4 text-sm text-gray-700 dark:text-gray-300 leading-relaxed">
          <p className="text-xs text-gray-500">Draft terms — please review before relying on these terms legally.</p>

          <section>
            <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-1">1. Service Description</h2>
            <p>
              SupportHub provides AI-assisted and human-agent support for VS Code questions. AI replies are
              automated guidance and may occasionally be inaccurate; you can request a human agent anytime.
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-1">2. Acceptable Use</h2>
            <p>
              You agree not to abuse rate limits, attempt to access other users&apos; conversations, share
              malicious content, or submit passwords or sensitive personal secrets into chat messages.
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-1">3. Account Responsibility</h2>
            <p>
              Keep your password confidential. You may delete your account and chat history at any time from
              your dashboard.
            </p>
          </section>
        </Card>
      </div>
    </div>
  );
};

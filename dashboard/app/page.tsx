'use client';

import { useEffect, useState } from 'react';
import axios from 'axios';

interface BookingStatus {
  booking_id: string;
  status: {
    confirmation: boolean;
    pre_arrival: boolean;
    checkout_reminder: boolean;
    review_request: boolean;
  };
}

interface ApiResponse {
  bookings: BookingStatus[];
  timestamp?: string;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/bookings';
const REFRESH_INTERVAL = 30000; // 30 seconds

export default function Dashboard() {
  const [bookings, setBookings] = useState<BookingStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<string>('');

  const fetchBookings = async () => {
    try {
      setError(null);
      const response = await axios.get<ApiResponse>(API_URL);
      setBookings(response.data.bookings);
      setLastUpdate(new Date().toLocaleTimeString());
      setLoading(false);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to fetch bookings';
      setError(errorMessage);
      setLoading(false);
    }
  };

  // Fetch bookings immediately on mount
  useEffect(() => {
    fetchBookings();
  }, []);

  // Set up auto-refresh every 30 seconds
  useEffect(() => {
    const interval = setInterval(fetchBookings, REFRESH_INTERVAL);
    return () => clearInterval(interval);
  }, []);

  const StatusIcon = ({ sent }: { sent: boolean }) => (
    <span className={`text-2xl ${sent ? 'text-green-600' : 'text-gray-300'}`}>
      {sent ? '✅' : '❌'}
    </span>
  );

  return (
    <div className="min-h-screen bg-gray-50 p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-4xl font-bold text-gray-900 mb-2">
            Airbnb Bot Dashboard
          </h1>
          <p className="text-gray-600 mb-4">
            Real-time email automation status
          </p>
          <div className="flex items-center justify-between">
            <div className="text-sm text-gray-500">
              {loading ? (
                <span>Loading...</span>
              ) : (
                <span>Last updated: {lastUpdate}</span>
              )}
            </div>
            <button
              onClick={fetchBookings}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
            >
              Refresh Now
            </button>
          </div>
        </div>

        {/* Error Message */}
        {error && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-8">
            <p className="text-red-800">
              <span className="font-semibold">Error:</span> {error}
            </p>
            <p className="text-red-700 text-sm mt-2">
              Make sure the bot API server is running on http://localhost:8000
            </p>
          </div>
        )}

        {/* Table */}
        <div className="bg-white rounded-lg shadow overflow-hidden">
          {bookings.length === 0 ? (
            <div className="p-8 text-center text-gray-500">
              <p className="text-lg">No bookings yet</p>
              <p className="text-sm mt-2">Bookings will appear here as they are detected</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-100 border-b border-gray-200">
                  <tr>
                    <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">
                      Booking ID
                    </th>
                    <th className="px-6 py-3 text-center text-sm font-semibold text-gray-900">
                      Confirmation
                    </th>
                    <th className="px-6 py-3 text-center text-sm font-semibold text-gray-900">
                      Pre-Arrival
                    </th>
                    <th className="px-6 py-3 text-center text-sm font-semibold text-gray-900">
                      Checkout
                    </th>
                    <th className="px-6 py-3 text-center text-sm font-semibold text-gray-900">
                      Review Request
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {bookings.map((booking) => (
                    <tr
                      key={booking.booking_id}
                      className="hover:bg-gray-50 transition-colors"
                    >
                      <td className="px-6 py-4 text-sm font-mono text-gray-900">
                        {booking.booking_id}
                      </td>
                      <td className="px-6 py-4 text-center">
                        <StatusIcon sent={booking.status.confirmation} />
                      </td>
                      <td className="px-6 py-4 text-center">
                        <StatusIcon sent={booking.status.pre_arrival} />
                      </td>
                      <td className="px-6 py-4 text-center">
                        <StatusIcon sent={booking.status.checkout_reminder} />
                      </td>
                      <td className="px-6 py-4 text-center">
                        <StatusIcon sent={booking.status.review_request} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Footer Info */}
        <div className="mt-8 p-4 bg-blue-50 border border-blue-200 rounded-lg">
          <p className="text-sm text-blue-800">
            <span className="font-semibold">✅ = Email sent</span> •{' '}
            <span className="font-semibold">❌ = Email pending</span>
          </p>
          <p className="text-sm text-blue-700 mt-2">
            Dashboard auto-refreshes every 30 seconds
          </p>
        </div>
      </div>
    </div>
  );
}

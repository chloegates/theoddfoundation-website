let trackingMap = null;
let trackingLayers = { pickup: null, dropoff: null, driver: null, route: null };
let trackingWatchId = null;
let trackingPollTimer = null;
let activeTrackingId = null;

function trackingIcon(label, className) {
    return L.divIcon({
        className: `tracker-marker ${className}`,
        html: `<span>${label}</span>`,
        iconSize: [34, 34],
        iconAnchor: [17, 17],
    });
}

function initTrackingMap(center, bounds) {
    const el = document.getElementById('tracking-map');
    if (!el || typeof L === 'undefined') return null;

    if (trackingMap) {
        trackingMap.remove();
        trackingMap = null;
    }

    trackingMap = L.map('tracking-map', {
        maxBounds: bounds || undefined,
        maxBoundsViscosity: 1.0,
        minZoom: 10,
    }).setView([center.lat, center.lng], 11);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap',
        maxZoom: 16,
        minZoom: 10,
    }).addTo(trackingMap);

    return trackingMap;
}

function clearTrackingLayers() {
    Object.values(trackingLayers).forEach(layer => {
        if (layer && trackingMap) trackingMap.removeLayer(layer);
    });
    trackingLayers = { pickup: null, dropoff: null, driver: null, route: null };
}

function renderTrackingMap(data) {
    if (!trackingMap || !data) return;

    clearTrackingLayers();

    const points = [];

    if (data.pickup_lat != null) {
        trackingLayers.pickup = L.marker([data.pickup_lat, data.pickup_lng], {
            icon: trackingIcon('🏪', 'tracker-marker--pickup'),
        }).addTo(trackingMap);
        trackingLayers.pickup.bindPopup(`<strong>Supplier</strong><br>${data.supplier_org}<br>Loading location`);
        points.push([data.pickup_lat, data.pickup_lng]);
    }

    if (data.dropoff_lat != null) {
        const partnerIcon = data.partner_type === 'university' ? '🏫' : '🏘️';
        const partnerLabel = data.partner_type === 'university' ? 'University' : 'Community Center';
        trackingLayers.dropoff = L.marker([data.dropoff_lat, data.dropoff_lng], {
            icon: trackingIcon(partnerIcon, 'tracker-marker--dropoff'),
        }).addTo(trackingMap);
        trackingLayers.dropoff.bindPopup(`<strong>${partnerLabel}</strong><br>${data.partner_org}<br>Delivery destination`);
        points.push([data.dropoff_lat, data.dropoff_lng]);
    }

    if (data.driver_lat != null) {
        trackingLayers.driver = L.marker([data.driver_lat, data.driver_lng], {
            icon: trackingIcon('🚚', 'tracker-marker--driver'),
            zIndexOffset: 1000,
        }).addTo(trackingMap);
        const truckLabel = data.driver_name || 'Supplier truck';
        trackingLayers.driver.bindPopup(`<strong>${truckLabel}</strong><br>Live truck location`);
        points.push([data.driver_lat, data.driver_lng]);
    }

    const route = [];
    if (data.pickup_lat != null) route.push([data.pickup_lat, data.pickup_lng]);
    if (data.driver_lat != null) route.push([data.driver_lat, data.driver_lng]);
    else if (data.pickup_lat != null && data.tracking_status === 'claimed') {
        route.push([data.pickup_lat, data.pickup_lng]);
    }
    if (data.dropoff_lat != null && ['delivering', 'delivered', 'at_pickup'].includes(data.tracking_status)) {
        route.push([data.dropoff_lat, data.dropoff_lng]);
    } else if (data.dropoff_lat != null && data.tracking_status !== 'claimed') {
        route.push([data.dropoff_lat, data.dropoff_lng]);
    }

    if (route.length >= 2) {
        trackingLayers.route = L.polyline(route, {
            color: '#2F4F3E',
            weight: 4,
            opacity: 0.75,
            dashArray: data.driver_lat == null ? '8 8' : null,
        }).addTo(trackingMap);
    }

    if (points.length) {
        trackingMap.fitBounds(points, { padding: [50, 50], maxZoom: 14 });
    }
}

function renderTrackingSteps(data) {
    const stepsEl = document.getElementById('tracking-steps');
    if (!stepsEl || !data?.tracking_steps) return;

    stepsEl.innerHTML = data.tracking_steps.map((step, index) => `
        <div class="tracker-step ${step.done ? 'tracker-step--done' : ''} ${data.tracking_status === step.key ? 'tracker-step--active' : ''}">
            <span class="tracker-step__dot">${step.done ? '✓' : index + 1}</span>
            <span class="tracker-step__label">${step.label}</span>
        </div>
    `).join('');
}

function renderTrackingSummary(data) {
    const statusEl = document.getElementById('tracking-status-label');
    const etaEl = document.getElementById('tracking-eta');
    const foodEl = document.getElementById('tracking-food');
    const emptyEl = document.getElementById('tracking-empty');

    if (emptyEl) emptyEl.hidden = !!data;
    if (!data) return;

    if (statusEl) statusEl.textContent = data.status_label || 'Tracking';
    if (etaEl) {
        etaEl.textContent = data.tracking_status === 'delivered'
            ? 'Delivered'
            : data.eta_minutes != null
                ? `ETA ${data.eta_minutes} min`
                : 'Calculating ETA…';
    }
    if (foodEl) {
        foodEl.textContent = `${data.food_name} · ${data.quantity} lbs · ${data.partner_org}`;
    }

    renderTrackingSteps(data);
    renderTrackingMap(data);
}

function fetchTracking(threadId) {
    return fetch(`/api/tracking/${threadId}`)
        .then(r => r.json())
        .then(data => {
            if (data.error) throw new Error(data.error);
            renderTrackingSummary(data);
            return data;
        });
}

function populateTrackingSelect(deliveries, selectedId) {
    const select = document.getElementById('tracking-select');
    if (!select) return selectedId;

    select.innerHTML = '';
    if (!deliveries.length) {
        select.innerHTML = '<option value="">No active deliveries</option>';
        select.disabled = true;
        renderTrackingSummary(null);
        return null;
    }

    select.disabled = false;
    deliveries.forEach(item => {
        const opt = document.createElement('option');
        opt.value = item.id;
        opt.textContent = `${item.food_name} → ${item.partner_org}`;
        if (String(item.id) === String(selectedId)) opt.selected = true;
        select.appendChild(opt);
    });

    const id = selectedId || deliveries[0].id;
    select.value = id;
    return id;
}

function startTrackingPoll(threadId) {
    if (trackingPollTimer) clearInterval(trackingPollTimer);
    activeTrackingId = threadId;
    if (!threadId) return;

    fetchTracking(threadId).catch(() => {});
    trackingPollTimer = setInterval(() => {
        fetchTracking(threadId).catch(() => {});
    }, 4000);
}

function stopLocationShare() {
    if (trackingWatchId != null && navigator.geolocation) {
        navigator.geolocation.clearWatch(trackingWatchId);
        trackingWatchId = null;
    }
    const btn = document.getElementById('btn-share-location');
    if (btn) {
        btn.textContent = 'Share Truck Location (Supplier)';
        btn.classList.remove('is-active');
    }
}

function postDriverLocation(threadId, driverName, lat, lng) {
    return fetch(`/api/tracking/${threadId}/location`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ driver_name: driverName, lat, lng }),
    }).then(r => r.json()).then(data => {
        if (data.error) throw new Error(data.error);
        renderTrackingSummary(data);
    });
}

function isInAtlantaMetro(lat, lng) {
    if (typeof atlantaBounds === 'undefined') return true;
    return (
        lat >= atlantaBounds.south
        && lat <= atlantaBounds.north
        && lng >= atlantaBounds.west
        && lng <= atlantaBounds.east
    );
}

function initPickupTracker(options = {}) {
    const {
        mapCenter,
        mapBounds = null,
        deliveries = [],
        selectedThreadId = null,
    } = options;

    const section = document.getElementById('pickup-tracker');
    if (!section) return;

    initTrackingMap(mapCenter || { lat: 33.775, lng: -84.365 }, mapBounds);

    const threadId = populateTrackingSelect(deliveries, selectedThreadId);
    startTrackingPoll(threadId);

    const select = document.getElementById('tracking-select');
    select?.addEventListener('change', () => {
        stopLocationShare();
        startTrackingPoll(parseInt(select.value, 10));
    });

    const shareBtn = document.getElementById('btn-share-location');
    const nameInput = document.getElementById('tracking-driver-name');

    const savedName = localStorage.getItem('odd-track-truck-name') || localStorage.getItem('odd-track-driver-name');
    if (savedName && nameInput) nameInput.value = savedName;

    shareBtn?.addEventListener('click', () => {
        const truckName = nameInput?.value.trim();
        if (!truckName) {
            nameInput?.focus();
            return;
        }
        localStorage.setItem('odd-track-truck-name', truckName);

        if (trackingWatchId != null) {
            stopLocationShare();
            return;
        }

        if (!navigator.geolocation) {
            alert('Geolocation is not supported on this device.');
            return;
        }

        if (!activeTrackingId) return;

        shareBtn.textContent = 'Stop Sharing Truck Location';
        shareBtn.classList.add('is-active');

        trackingWatchId = navigator.geolocation.watchPosition(
            pos => {
                const { latitude, longitude } = pos.coords;
                if (typeof atlantaBounds !== 'undefined' && !isInAtlantaMetro(latitude, longitude)) {
                    return;
                }
                postDriverLocation(activeTrackingId, truckName, latitude, longitude).catch(err => {
                    if (err?.message) alert(err.message);
                });
            },
            () => alert('Could not access your location or it is outside the Atlanta metro area.'),
            { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 }
        );
    });
}

document.addEventListener('DOMContentLoaded', () => {
    if (typeof pickupTrackerConfig !== 'undefined') {
        initPickupTracker(pickupTrackerConfig);
    }
});

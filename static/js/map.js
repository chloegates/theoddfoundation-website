let surplusMap = null;
let mapMarkers = [];
let userMarker = null;
let radiusCircle = null;
let mapState = {
    userLat: null,
    userLng: null,
    userLabel: null,
    radius: 25,
    surplusOnly: true,
};

function initSurplusMap(center, bounds) {
    const mapEl = document.getElementById('surplus-map');
    if (!mapEl || typeof L === 'undefined') return null;

    const map = L.map('surplus-map', {
        maxBounds: bounds || undefined,
        maxBoundsViscosity: 1.0,
        minZoom: 9,
    }).setView([center.lat, center.lng], 10);

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        maxZoom: 16,
        minZoom: 9,
    }).addTo(map);

    return map;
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

function milesToMeters(miles) {
    return miles * 1609.34;
}

function setUserLocation(lat, lng, label) {
    mapState.userLat = lat;
    mapState.userLng = lng;
    mapState.userLabel = label;

    if (!surplusMap) return;

    if (userMarker) surplusMap.removeLayer(userMarker);
    if (radiusCircle) surplusMap.removeLayer(radiusCircle);

    userMarker = L.circleMarker([lat, lng], {
        radius: 10,
        fillColor: '#4A5759',
        color: '#3A4547',
        weight: 3,
        opacity: 1,
        fillOpacity: 1,
    }).addTo(surplusMap);
    userMarker.bindPopup(`<strong>Your location</strong><br>${label}`);

    radiusCircle = L.circle([lat, lng], {
        radius: milesToMeters(mapState.radius),
        color: '#4A5759',
        fillColor: '#B0C4B1',
        fillOpacity: 0.15,
        weight: 2,
        dashArray: '6 4',
    }).addTo(surplusMap);

    surplusMap.setView([lat, lng], getZoomForRadius(mapState.radius));
}

function getZoomForRadius(miles) {
    if (miles <= 5) return 12;
    if (miles <= 10) return 11;
    if (miles <= 25) return 10;
    return 9;
}

function fetchNearbyStores() {
    if (mapState.userLat === null || mapState.userLng === null) {
        return fetch('/api/map').then(r => r.json());
    }

    const params = new URLSearchParams({
        lat: mapState.userLat,
        lng: mapState.userLng,
        radius: mapState.radius,
        surplus_only: mapState.surplusOnly,
    });
    return fetch(`/api/map?${params}`).then(r => r.json());
}

function updateSurplusMap(stores) {
    const emptyEl = document.getElementById('map-empty');
    const listEl = document.getElementById('nearby-list');
    const countEl = document.getElementById('results-count');
    if (!surplusMap) return;

    mapMarkers.forEach(marker => surplusMap.removeLayer(marker));
    mapMarkers = [];

    const bounds = [];
    let hasSurplus = false;

    const chainColors = {
        Publix: { base: '#0068b3', border: '#004d87' },
        Kroger: { base: '#004c97', border: '#003366' },
        Walmart: { base: '#0071ce', border: '#004f9a' },
        'Whole Foods': { base: '#2d6a4f', border: '#1b4332' },
        "Trader Joe's": { base: '#c8102e', border: '#8b0a1f' },
        Aldi: { base: '#f57c00', border: '#c45c00' },
        Costco: { base: '#e31837', border: '#a81028' },
        Sprouts: { base: '#4a7729', border: '#35561d' },
        'Farmers Market': { base: '#8b4513', border: '#5c2e0a' },
        Farm: { base: '#6b8e23', border: '#4a6318' },
    };

    if (mapState.userLat !== null) {
        bounds.push([mapState.userLat, mapState.userLng]);
    }

    stores.forEach(store => {
        const colors = chainColors[store.chain] || chainColors.Farm;
        const hasStock = store.has_surplus;
        if (hasStock) hasSurplus = true;

        const radius = hasStock
            ? Math.min(22, 10 + store.total_lbs * 0.6)
            : 7;

        const marker = L.circleMarker([store.lat, store.lng], {
            radius,
            fillColor: hasStock ? colors.base : '#DEDBD2',
            color: hasStock ? colors.border : '#B0C4B1',
            weight: hasStock ? 2 : 1,
            opacity: 1,
            fillOpacity: hasStock ? 0.85 : 0.55,
        }).addTo(surplusMap);

        const typeLabel = store.type === 'farm' ? 'Farm' : store.chain;
        const distText = store.distance_miles != null
            ? `<br><span>${store.distance_miles} mi away</span>`
            : '';

        let popupBody = `
            <strong>${store.location}</strong><br>
            <span class="map-popup-type">${typeLabel}</span>${distText}<br>
            <span class="map-popup-address">${store.address}</span>
        `;

        if (hasStock) {
            const itemsList = store.items
                .map(item => `<li>${item.name} — ${item.quantity} lbs</li>`)
                .join('');
            popupBody += `
                <hr class="map-popup-divider">
                <span><strong>${store.total_lbs} lbs</strong> surplus · ${store.listing_count} listing(s)</span>
                <ul class="map-popup-list">${itemsList}</ul>
            `;
        } else {
            popupBody += `<hr class="map-popup-divider"><span>No active surplus listed</span>`;
        }

        marker.bindPopup(popupBody);
        marker._storeLat = store.lat;
        marker._storeLng = store.lng;
        mapMarkers.push(marker);
        bounds.push([store.lat, store.lng]);
    });

    if (emptyEl) {
        emptyEl.hidden = stores.length > 0 && (!mapState.surplusOnly || hasSurplus);
    }

    if (listEl) {
        listEl.innerHTML = '';
        stores.forEach(store => {
            const item = document.createElement('div');
            item.className = `nearby-item${store.has_surplus ? ' has-surplus' : ''}`;
            const dist = store.distance_miles != null ? `${store.distance_miles} mi` : '';
            const surplus = store.has_surplus
                ? `${store.total_lbs} lbs surplus`
                : 'No surplus';
            item.innerHTML = `
                <div class="nearby-item-info">
                    <strong>${store.location}</strong>
                    <span>${store.chain} · ${surplus}</span>
                </div>
                <span class="nearby-item-distance">${dist}</span>
            `;
            item.addEventListener('click', () => {
                surplusMap.setView([store.lat, store.lng], 14);
                markerForStore(store.lat, store.lng)?.openPopup();
            });
            listEl.appendChild(item);
        });
    }

    if (countEl) {
        const surplusCount = stores.filter(s => s.has_surplus).length;
        const titleEl = document.getElementById('results-title');
        if (mapState.userLat !== null) {
            if (titleEl) titleEl.textContent = 'Nearby locations';
            countEl.textContent = mapState.surplusOnly
                ? `${stores.length} with surplus nearby`
                : `${stores.length} nearby · ${surplusCount} with surplus`;
        } else {
            if (titleEl) titleEl.textContent = 'All network locations';
            countEl.textContent = `${stores.length} total · ${surplusCount} with surplus`;
        }
    }

    if (mapState.userLat !== null && radiusCircle) {
        radiusCircle.setRadius(milesToMeters(mapState.radius));
    }

    if (bounds.length > 1) {
        surplusMap.fitBounds(bounds, { padding: [40, 40] });
    } else if (bounds.length === 1) {
        surplusMap.setView(bounds[0], getZoomForRadius(mapState.radius));
    }
}

function markerForStore(lat, lng) {
    return mapMarkers.find(m => m._storeLat === lat && m._storeLng === lng);
}

function refreshMap() {
    fetchNearbyStores()
        .then(updateSurplusMap)
        .catch(() => {});
}

function setStatus(el, message, type) {
    if (!el) return;
    el.textContent = message;
    el.className = `location-status${type ? ` ${type}` : ''}`;
}

function initLocationSearch() {
    const tabs = document.querySelectorAll('.location-tab');
    const panels = document.querySelectorAll('.location-tab-panel');
    const btnLocation = document.getElementById('btn-use-location');
    const locationStatus = document.getElementById('location-status');
    const searchForm = document.getElementById('location-search-form');
    const searchStatus = document.getElementById('search-status');
    const surplusCheckbox = document.getElementById('surplus-only');
    const radiusSelect = document.getElementById('search-radius');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            panels.forEach(p => p.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById(`tab-${tab.dataset.tab}`).classList.add('active');
        });
    });

    if (surplusCheckbox) {
        surplusCheckbox.addEventListener('change', () => {
            mapState.surplusOnly = surplusCheckbox.checked;
            refreshMap();
        });
    }

    if (radiusSelect) {
        radiusSelect.addEventListener('change', () => {
            mapState.radius = parseFloat(radiusSelect.value);
            if (mapState.userLat !== null) {
                setUserLocation(mapState.userLat, mapState.userLng, mapState.userLabel);
            }
            refreshMap();
        });
    }

    if (btnLocation) {
        btnLocation.addEventListener('click', () => {
            setStatus(locationStatus, 'Getting your location…');
            if (!navigator.geolocation) {
                setStatus(locationStatus, 'Geolocation is not supported by your browser.', 'error');
                return;
            }
            navigator.geolocation.getCurrentPosition(
                pos => {
                    const { latitude, longitude } = pos.coords;
                    if (!isInAtlantaMetro(latitude, longitude)) {
                        setStatus(
                            locationStatus,
                            'Your location is outside the Atlanta metro area. Use Enter Location to search locally.',
                            'error'
                        );
                        return;
                    }
                    setUserLocation(latitude, longitude, 'Current location');
                    mapState.surplusOnly = surplusCheckbox?.checked ?? true;
                    mapState.radius = parseFloat(radiusSelect?.value || 25);
                    setStatus(locationStatus, 'Location found. Showing nearby stores.', 'success');
                    refreshMap();
                },
                () => setStatus(locationStatus, 'Could not access your location. Try entering an address instead.', 'error'),
                { enableHighAccuracy: true, timeout: 10000 }
            );
        });
    }

    if (searchForm) {
        searchForm.addEventListener('submit', e => {
            e.preventDefault();
            const address = document.getElementById('search-address').value.trim();
            const city = document.getElementById('search-city').value.trim();
            const state = document.getElementById('search-state').value.trim();
            const zip = document.getElementById('search-zip').value.trim();

            if (!address && !city && !state && !zip) {
                setStatus(searchStatus, 'Enter a city, state, zip code, or address.', 'error');
                return;
            }

            setStatus(searchStatus, 'Searching…');
            const params = new URLSearchParams();
            if (address) params.set('address', address);
            if (city) params.set('city', city);
            if (state) params.set('state', state);
            if (zip) params.set('zip', zip);

            fetch(`/api/geocode?${params}`)
                .then(r => r.json().then(data => ({ ok: r.ok, data })))
                .then(({ ok, data }) => {
                    if (!ok) {
                        setStatus(searchStatus, data.error || 'Location not found.', 'error');
                        return;
                    }
                    mapState.radius = parseFloat(radiusSelect?.value || 25);
                    mapState.surplusOnly = surplusCheckbox?.checked ?? true;
                    setUserLocation(data.lat, data.lng, data.label);
                    setStatus(searchStatus, `Showing stores near ${data.label}`, 'success');
                    refreshMap();
                })
                .catch(() => setStatus(searchStatus, 'Search failed. Please try again.', 'error'));
        });
    }
}

import base64
from urllib.parse import quote
import uuid

import requests
import logging

from ycast import __version__, my_filter
import ycast.vtuner as vtuner
import ycast.generic as generic
from ycast.my_filter import check_station, begin_filter, end_filter, get_limit
from ycast.generic import get_json_attr
from unidecode import unidecode

API_ENDPOINT = "https://de1.api.radio-browser.info"
ID_PREFIX = "RB"
REQUEST_TIMEOUT = 10

station_cache = {}


class Station:
    def __init__(self, station_json):
        self.stationuuid = generic.get_json_attr(station_json, 'stationuuid')
        self.id = generic.generate_stationid_with_prefix(
            base64.urlsafe_b64encode(uuid.UUID(self.stationuuid).bytes).decode(), ID_PREFIX)
        self.name = unidecode(generic.get_json_attr(station_json, 'name') or '')

        self.url = generic.get_json_attr(station_json, 'url_resolved')
        if not self.url:
            self.url = generic.get_json_attr(station_json, 'url')

        self.icon = generic.get_json_attr(station_json, 'favicon')
        tags_raw = generic.get_json_attr(station_json, 'tags') or ''
        self.description = unidecode(tags_raw)
        self.tags = tags_raw.split(',')
        self.countrycode = generic.get_json_attr(station_json, 'countrycode')
        self.language = generic.get_json_attr(station_json, 'language')
        self.languagecodes = generic.get_json_attr(station_json, 'languagecodes')
        self.votes = generic.get_json_attr(station_json, 'votes')
        self.codec = generic.get_json_attr(station_json, 'codec')
        self.bitrate = generic.get_json_attr(station_json, 'bitrate')

    def to_vtuner(self):
        return vtuner.Station(self.id, self.name,
                              self.description, self.url, self.icon,
                              self.tags[0], self.countrycode, self.codec, self.bitrate, None)
    def to_dict(self):
        return {'name': self.name , 'url': self.url, 'icon': self.icon, 'description': self.description }

    def get_playable_url(self):
        try:
            playable_url_json = request('url/' + str(self.stationuuid))
            if isinstance(playable_url_json, dict) and playable_url_json.get('url'):
                self.url = playable_url_json['url']
            else:
                logging.error("Could not retrieve first playlist item for station with id '%s'", self.stationuuid)
        except (IndexError, KeyError, TypeError):
            logging.error("Could not retrieve first playlist item for station with id '%s'", self.stationuuid)


def request(url):
    logging.debug("Radiobrowser API request: %s", url)
    headers = {'Accept': 'application/json', 'User-Agent': generic.USER_AGENT + '/' + __version__}
    try:
        response = requests.get(API_ENDPOINT + '/json/' + url, headers=headers, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.RequestException as err:
        logging.error("Connection to Radiobrowser API failed (%s)", err)
        return {}
    if response.status_code != 200:
        logging.error("Could not fetch data from Radiobrowser API (HTML status %s)", response.status_code)
        return {}
    try:
        return response.json()
    except ValueError as err:
        logging.error("Invalid JSON received from Radiobrowser API (%s)", err)
        return {}


def _request_list(url):
    data = request(url)
    if isinstance(data, list):
        return data
    if data:
        logging.error("Unexpected JSON type from Radiobrowser API (expected list, got %s)", type(data).__name__)
    return []


def get_station_by_id(vtune_id):
    global station_cache
    station = station_cache.get(vtune_id)
    if station:
        return station
    # decode
    try:
        uidbase64 = generic.get_stationid_without_prefix(vtune_id)
        uid = str(uuid.UUID(base64.urlsafe_b64decode(uidbase64).hex()))
    except (ValueError, TypeError):
        return None
    # no item in cache, do request
    station_json = _request_list('stations/byuuid?uuids=' + uid)
    if station_json and isinstance(station_json[0], dict):
        station = Station(station_json[0])
        if station:
            station_cache[station.id] = station
        return station
    return None


_country_lookup_attempted = False


def _update_country_map(countries_raw):
    mapping = {}
    for country_raw in countries_raw:
        if isinstance(country_raw, dict):
            code = get_json_attr(country_raw, 'iso_3166_1')
            name = get_json_attr(country_raw, 'name')
            if code and name:
                mapping[str(code).upper()] = name
    if mapping:
        my_filter.set_country_map(mapping)


def _resolve_countries():
    global _country_lookup_attempted
    if _country_lookup_attempted:
        return
    _country_lookup_attempted = True
    _update_country_map(_request_list('countries'))


my_filter.set_country_resolver(_resolve_countries)


def _sort_country_directories(country_directories):
    priority_list = my_filter.get_priority_countries()
    priority_rank = {}
    for idx, entry in enumerate(priority_list):
        key = str(entry).strip()
        if not key:
            continue
        resolved_name = my_filter.country_name_map.get(key.upper(), key)
        priority_rank.setdefault(resolved_name.casefold(), idx)
        priority_rank.setdefault(key.casefold(), idx)

    default_rank = len(priority_list)
    country_directories.sort(
        key=lambda d: (priority_rank.get(d.name.casefold(), default_rank), d.displayname.casefold())
    )
    return country_directories


def get_country_directories():
    country_directories = []
    apicall = 'countries'
    if not get_limit('SHOW_BROKEN_STATIONS'):
        apicall += '?hidebroken=true'
    countries_raw = _request_list(apicall)
    _update_country_map(countries_raw)
    for country_raw in countries_raw:
        if not isinstance(country_raw, dict):
            continue
        if get_json_attr(country_raw, 'name') and get_json_attr(country_raw, 'stationcount') and \
                int(get_json_attr(country_raw, 'stationcount')) > get_limit('MINIMUM_COUNT_COUNTRY'):
            if my_filter.chk_parameter('country', get_json_attr(country_raw, 'name')):
                country_directories.append(generic.Directory(get_json_attr(country_raw, 'name'),
                                                             get_json_attr(country_raw, 'stationcount')))
    return _sort_country_directories(country_directories)


def get_language_directories():
    language_directories = []
    apicall = 'languages'
    if not get_limit('SHOW_BROKEN_STATIONS'):
        apicall += '?hidebroken=true'
    languages_raw = _request_list(apicall)
    for language_raw in languages_raw:
        if not isinstance(language_raw, dict):
            continue
        if get_json_attr(language_raw, 'name') and get_json_attr(language_raw, 'stationcount') and \
                int(get_json_attr(language_raw, 'stationcount')) > get_limit('MINIMUM_COUNT_LANGUAGE'):
            if my_filter.chk_parameter('languagecodes', get_json_attr(language_raw, 'iso_639')):
                language_directories.append(generic.Directory(get_json_attr(language_raw, 'name'),
                                                              get_json_attr(language_raw, 'stationcount'),
                                                              get_json_attr(language_raw, 'name').title()))
    language_directories.sort(key=lambda d: d.displayname.casefold())
    return language_directories


def get_genre_directories():
    genre_directories = []
    apicall = 'tags'
    if not get_limit('SHOW_BROKEN_STATIONS'):
        apicall += '?hidebroken=true'
    genres_raw = _request_list(apicall)
    for genre_raw in genres_raw:
        if not isinstance(genre_raw, dict):
            continue
        if get_json_attr(genre_raw, 'name') and get_json_attr(genre_raw, 'stationcount') and \
                int(get_json_attr(genre_raw, 'stationcount')) > get_limit('MINIMUM_COUNT_GENRE'):
            if my_filter.chk_parameter('tags', get_json_attr(genre_raw, 'name')):
                genre_directories.append(generic.Directory(get_json_attr(genre_raw, 'name'),
                                                       get_json_attr(genre_raw, 'stationcount'),
                                                       get_json_attr(genre_raw, 'name').capitalize()))
    return genre_directories


def get_stations_by_country(country):
    begin_filter()
    station_cache.clear()
    stations = []
    stations_list_json = _request_list(
        'stations/search?order=name&reverse=false&countryExact=true&country=' + quote(str(country), safe=''))
    for station_json in stations_list_json:
        if isinstance(station_json, dict) and check_station(station_json):
            cur_station = Station(station_json)
            station_cache[cur_station.id] = cur_station
            stations.append(cur_station)
    end_filter()
    return stations


def get_stations_by_language(language):
    begin_filter()
    station_cache.clear()
    stations = []
    stations_list_json = _request_list(
        'stations/search?order=name&reverse=false&languageExact=true&language=' + quote(str(language), safe=''))
    for station_json in stations_list_json:
        if isinstance(station_json, dict) and check_station(station_json):
            cur_station = Station(station_json)
            station_cache[cur_station.id] = cur_station
            stations.append(cur_station)
    end_filter()
    return stations


def get_stations_by_genre(genre):
    begin_filter()
    station_cache.clear()
    stations = []
    stations_list_json = _request_list(
        'stations/search?order=name&reverse=false&tagExact=true&tag=' + quote(str(genre), safe=''))
    for station_json in stations_list_json:
        if isinstance(station_json, dict) and check_station(station_json):
            cur_station = Station(station_json)
            station_cache[cur_station.id] = cur_station
            stations.append(cur_station)
    end_filter()
    return stations


def get_stations_by_votes(limit=get_limit('DEFAULT_STATION_LIMIT')):
    begin_filter()
    station_cache.clear()
    stations = []
    stations_list_json = _request_list('stations?order=votes&reverse=true&limit=' + str(limit))
    for station_json in stations_list_json:
        if isinstance(station_json, dict) and check_station(station_json):
            cur_station = Station(station_json)
            station_cache[cur_station.id] = cur_station
            stations.append(cur_station)
    end_filter()
    return stations


def search(name, limit=get_limit('DEFAULT_STATION_LIMIT')):
    begin_filter()
    station_cache.clear()
    stations = []
    stations_list_json = _request_list(
        'stations/search?order=name&reverse=false&limit=' + str(limit) + '&name=' + quote(str(name), safe=''))
    for station_json in stations_list_json:
        if isinstance(station_json, dict) and check_station(station_json):
            cur_station = Station(station_json)
            station_cache[cur_station.id] = cur_station
            stations.append(cur_station)
    end_filter()
    return stations

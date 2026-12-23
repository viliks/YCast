import logging
import os
import unittest
from io import StringIO

import flask

from ycast import my_filter, generic, radiobrowser, my_recentlystation


class MyTestCase(unittest.TestCase):

    logging.getLogger().setLevel(logging.DEBUG)
    generic.init_base_dir("/.test_ycast")
    my_filter.init_filter_file()


    def test_verify_values(self):
        assert my_filter.verify_value(None, None)
        assert my_filter.verify_value('', None)
        assert my_filter.verify_value('', '')
        assert my_filter.verify_value(None, '')
        assert my_filter.verify_value(3, 3)
        assert my_filter.verify_value('3', 3)
        assert my_filter.verify_value('3', '3')
        assert my_filter.verify_value('3', '3,4,5')
        assert my_filter.verify_value(['3','5'], '3')
        assert my_filter.verify_value(['3','5'], '3,6')
        assert my_filter.verify_value([3,4,5,6], 5)

        assert not my_filter.verify_value('', '3')
        assert not my_filter.verify_value(3, 4)
        assert not my_filter.verify_value('3', 4)
        assert not my_filter.verify_value('4', '3')
        assert not my_filter.verify_value(['3,4,5,6'], '9')
        assert not my_filter.verify_value(['3,4,5,6'], '9,8')

    def test_init_filter(self):
        my_filter.begin_filter()
        filter_dictionary={ "whitelist" : my_filter.white_list, "blacklist" : my_filter.black_list}
        for elem in filter_dictionary:
            logging.warning("Name filtertype: %s", elem)
            filter_param = filter_dictionary[elem]
            if filter_param:
                for par in filter_param:
                    logging.warning("    Name paramter: %s", par)
            else:
                logging.warning("    <empty list>")

    def test_station_search(self):
        # hard test for filter
        my_filter.white_list={}
        my_filter.black_list={}
        stations = radiobrowser.search('Pinguin Pop')
        logging.info("Stations found (%d)", len(stations))
        assert len(stations) == 1
        my_filter.white_list={}
        my_filter.black_list={ "countrycode": 'NL'}
        stations = radiobrowser.search('Pinguin Pop')
        logging.info("Stations found (%d)", len(stations))
        assert len(stations) == 0

    def test_station_by_country(self):
        my_filter.white_list={ "codec" : "OGG" }
        my_filter.black_list={ }
        stations = radiobrowser.get_stations_by_country('Germany')
        logging.info("Stations (%d)", len(stations))
        # Currently yields 40 but is not fixed of course
        assert len(stations) > 20 and len(stations) < 70

    def test_station_by_language(self):
        my_filter.white_list={ "codec" : "AAC"}
        my_filter.black_list={"countrycode": "NL"}
        stations = radiobrowser.get_stations_by_language('dutch')
        logging.info("Stations (%d)", len(stations))
        # With this filter there is only 1 (atm).
        assert len(stations) == 1

    def test_station_by_genre(self):
        my_filter.white_list={"bitrate" : 320}
        my_filter.black_list={}
        stations = radiobrowser.get_stations_by_genre('rock')
        logging.info("Stations (%d)", len(stations))
        # Currently yields 86 but is not fixed of course
        assert len(stations) > 50 and len(stations) < 100

    def test_station_by_votes(self):
        my_filter.white_list={}
        my_filter.black_list={}
        stations = radiobrowser.get_stations_by_votes()
        logging.info("Stations (%d)", len(stations))
        assert len(stations) == my_filter.get_limit('DEFAULT_STATION_LIMIT')
        #stations = radiobrowser.get_stations_by_votes(10000)
        #logging.info("Stations (%d)", len(stations))
        #assert len(stations) == 10000

    def test_get_languages(self):
        my_filter.white_list={ 'languagecodes' : ['en','no'] }
        my_filter.black_list={}
        result = radiobrowser.get_language_directories()
        logging.info("Languages (%d)", len(result))
        assert len(result) == 2

    def test_get_countries(self):
        # Test for Germany only 1, nach der Wiedervereinigung...
        my_filter.white_list={ 'country' : 'Germany' }
        my_filter.black_list={}

        result = radiobrowser.get_country_directories()
        logging.info("Countries (%d)", len(result))
        assert len(result) == 1

    def test_get_genre(self):
        my_filter.white_list={ 'tags' : ['rock','pop'] }
        my_filter.black_list={}
        result = radiobrowser.get_genre_directories()
        logging.info("Genres (%d)", len(result))
        # Not a useful test, changes all the time
        #assert len(result) < 300

    def test_get_limits(self):
        result = my_filter.get_limit('MINIMUM_COUNT_COUNTRY')
        assert result == 5
        result = my_filter.get_limit('SHOW_BROKEN_STATIONS')
        assert result == False

    def test_recently_hit(self):

        try:
            os.remove(my_recentlystation.get_recently_file())
        except Exception:
            pass

        result = my_recentlystation.get_stations_by_vote()
        assert len(result) == 0

        result = my_recentlystation.get_recently_stations_dictionary()
        assert result is None

        i = 0
        while i < 10:
            my_recentlystation.signal_station_selected('NAME ' + str(i), 'http://dummy/' + str(i),
                                                       'http://icon' + str(i))
            i = i+1

        result = my_recentlystation.get_recently_stations_dictionary()
        assert my_recentlystation.directory_name()
        assert result[my_recentlystation.directory_name()]

        my_recentlystation.signal_station_selected('Konverenz: Sport', 'http://dummy/' + str(i),
                                                   'http://icon' + str(i))
        my_recentlystation.signal_station_selected('Konverenz: Sport', 'http://dummy/' + str(i),
                                                   'http://icon' + str(i))
        my_recentlystation.signal_station_selected('Konverenz: Sport', 'http://dummy/' + str(i),
                                                   'http://icon' + str(i))

        i = 6
        while i < 17:
            my_recentlystation.signal_station_selected('NAME ' + str(i), 'http://dummy/' + str(i),
                                                       'http://icon' + str(i))
            i = i+1

        result = my_recentlystation.get_recently_stations_dictionary()
        assert result[my_recentlystation.directory_name()]

        result = my_recentlystation.get_stations_by_vote()
        assert len(result) == 5

        j = 0
        while j < 6:
            i = 6
            while i < 9:
                my_recentlystation.signal_station_selected('NAME ' + str(i), 'http://dummy/' + str(i),
                                                           'http://icon' + str(i))
                i = i+1
            j = j+1
        result = my_recentlystation.get_stations_by_vote()
        assert len(result) == 5

    def test_get_station_by_id_cache_miss(self):
        from unittest.mock import patch
        from ycast import server

        other_station = radiobrowser.Station({
            'stationuuid': '00000000-0000-0000-0000-000000000001',
            'name': 'Other Station',
            'url_resolved': 'http://example.com/other',
            'favicon': '',
            'tags': 'pop',
            'countrycode': 'DE',
            'language': 'german',
            'languagecodes': 'de',
            'votes': 10,
            'codec': 'MP3',
            'bitrate': 128,
        })
        target_json = [{
            'stationuuid': '960f00de-0601-11e8-ae97-52543be04c81',
            'name': 'Target Station',
            'url_resolved': 'http://example.com/target',
            'favicon': '',
            'tags': 'rock',
            'countrycode': 'DE',
            'language': 'german',
            'languagecodes': 'de',
            'votes': 20,
            'codec': 'MP3',
            'bitrate': 128,
        }]

        radiobrowser.station_cache.clear()
        radiobrowser.station_cache[other_station.id] = other_station

        with patch('ycast.radiobrowser.request', return_value=target_json) as mock_req:
            station = radiobrowser.get_station_by_id('RB_lg8A3gYBEeiul1JUO-BMgQ==')
            self.assertIsNotNone(station)
            self.assertEqual(station.name, 'Target Station')
            mock_req.assert_called_once_with('stations/byuuid?uuids=960f00de-0601-11e8-ae97-52543be04c81')

        # Invalid RB_ ID should return None instead of raising
        self.assertIsNone(radiobrowser.get_station_by_id('RB_not_valid_base64'))

        # Grundig search endpoint with populated cache missing the requested ID
        radiobrowser.station_cache.clear()
        radiobrowser.station_cache[other_station.id] = other_station

        def fake_request(url):
            if url.startswith('url/'):
                return {'url': 'http://example.com/target'}
            return target_json

        with patch('ycast.radiobrowser.request', side_effect=fake_request):
            client = server.app.test_client()
            resp = client.get('/setupapp/grundig/asp/BrowseXML/Search.asp?search=RB_lg8A3gYBEeiul1JUO-BMgQ==')
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b'Target Station', resp.data)

    def test_radiobrowser_invalid_json_and_types(self):
        from unittest.mock import Mock, patch

        bad_response = Mock()
        bad_response.status_code = 200
        bad_response.json.side_effect = ValueError('Expecting value')
        with patch('ycast.radiobrowser.requests.get', return_value=bad_response) as mock_get:
            self.assertEqual(radiobrowser.request('countries'), {})
            self.assertEqual(radiobrowser._request_list('countries'), [])
            self.assertEqual(mock_get.call_args.kwargs.get('timeout'), radiobrowser.REQUEST_TIMEOUT)

        dict_response = Mock()
        dict_response.status_code = 200
        dict_response.json.return_value = {'error': 'unexpected'}
        with patch('ycast.radiobrowser.requests.get', return_value=dict_response):
            self.assertEqual(radiobrowser.get_country_directories(), [])

    def test_radiobrowser_query_encoding_and_headers(self):
        from unittest.mock import Mock, patch

        ok_response = Mock()
        ok_response.status_code = 200
        ok_response.json.return_value = []
        with patch('ycast.radiobrowser.requests.get', return_value=ok_response) as mock_get:
            radiobrowser.search('Rock & Pop #1?')
            called_url = mock_get.call_args.args[0]
            called_headers = mock_get.call_args.kwargs['headers']
            self.assertIn('name=Rock%20%26%20Pop%20%231%3F', called_url)
            self.assertEqual(called_headers.get('Accept'), 'application/json')
            self.assertNotIn('content-type', called_headers)

    def test_filter_country_fallback_without_deprecated_field(self):
        from unittest.mock import patch

        station_de = {'name': 'DE Station', 'countrycode': 'DE'}
        station_nl = {'name': 'NL Station', 'countrycode': 'NL'}

        saved_white = dict(my_filter.white_list)
        saved_black = dict(my_filter.black_list)
        saved_map = dict(my_filter.country_name_map)
        try:
            my_filter.set_country_map({})
            radiobrowser._country_lookup_attempted = False
            countries_payload = [
                {'name': 'Germany', 'iso_3166_1': 'DE', 'stationcount': 100},
                {'name': 'Netherlands', 'iso_3166_1': 'NL', 'stationcount': 50},
            ]
            with patch('ycast.radiobrowser._request_list', return_value=countries_payload) as mock_countries:
                my_filter.white_list = {'country': 'Germany'}
                my_filter.black_list = {}
                self.assertTrue(my_filter.check_station(station_de))
                self.assertFalse(my_filter.check_station(station_nl))
                mock_countries.assert_called_once_with('countries')

                my_filter.white_list = {}
                my_filter.black_list = {'country': 'Netherlands'}
                self.assertTrue(my_filter.check_station(station_de))
                self.assertFalse(my_filter.check_station(station_nl))
        finally:
            my_filter.white_list = saved_white
            my_filter.black_list = saved_black
            my_filter.set_country_map(saved_map)
            radiobrowser._country_lookup_attempted = False

    def test_server_json_validation(self):
        from unittest.mock import patch
        from ycast import server

        client = server.app.test_client()

        # Malformed JSON -> 400
        resp = client.post('/control/filter/blacklist', data='{bad', content_type='application/json')
        self.assertEqual(resp.status_code, 400)

        # Wrong JSON type (array instead of object) -> 400
        resp = client.post('/control/filter/blacklist', data='["a"]', content_type='application/json')
        self.assertEqual(resp.status_code, 400)

        # Bookmark endpoint with invalid payload -> 400
        resp = client.post('/api/bookmarks', data='{"name": "x"}', content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        resp = client.post('/api/bookmarks', data='[{"name": "x"}]', content_type='application/json')
        self.assertEqual(resp.status_code, 400)

        # Content-Type with charset should be accepted on valid payload
        with patch('ycast.my_stations.putBookmarkJson', return_value=[]) as mock_put:
            resp = client.post(
                '/api/bookmarks',
                data='[{"description": "Pop", "name": "Test", "url": "http://example.com", "icon": null}]',
                content_type='application/json; charset=utf-8',
            )
            self.assertEqual(resp.status_code, 200)
            mock_put.assert_called_once()

    def test_country_directory_sorting(self):
        from unittest.mock import patch

        saved_white = dict(my_filter.white_list)
        saved_black = dict(my_filter.black_list)
        saved_priority = my_filter.get_priority_countries()
        saved_map = dict(my_filter.country_name_map)

        mock_countries = [
            {'name': 'Zimbabwe', 'iso_3166_1': 'ZW', 'stationcount': 20},
            {'name': 'Germany', 'iso_3166_1': 'DE', 'stationcount': 500},
            {'name': 'austria', 'iso_3166_1': 'AT', 'stationcount': 100},
            {'name': 'Brazil', 'iso_3166_1': 'BR', 'stationcount': 300},
            {'name': 'France', 'iso_3166_1': 'FR', 'stationcount': 200},
            {'name': 'TinyLand', 'iso_3166_1': 'TL', 'stationcount': 1},
        ]

        try:
            my_filter.white_list = {}
            my_filter.black_list = {}

            # Without priority_countries -> purely alphabetical (case-insensitive)
            my_filter.set_priority_countries([])
            with patch('ycast.radiobrowser._request_list', return_value=mock_countries):
                dirs = radiobrowser.get_country_directories()
            self.assertEqual([d.name for d in dirs], ['austria', 'Brazil', 'France', 'Germany', 'Zimbabwe'])

            # With priority_countries using ISO codes and names -> priority order first, then alphabetical
            my_filter.set_priority_countries(['DE', 'Austria'])
            with patch('ycast.radiobrowser._request_list', return_value=mock_countries):
                dirs = radiobrowser.get_country_directories()
            self.assertEqual([d.name for d in dirs], ['Germany', 'austria', 'Brazil', 'France', 'Zimbabwe'])

            # Loading priority_countries from filter.yml
            with patch('ycast.generic.read_yaml_file', return_value={'priority_countries': ['FR', 'Zimbabwe']}):
                my_filter.init_filter_file()
            with patch('ycast.radiobrowser._request_list', return_value=mock_countries):
                dirs = radiobrowser.get_country_directories()
            self.assertEqual([d.name for d in dirs], ['France', 'Zimbabwe', 'austria', 'Brazil', 'Germany'])
        finally:
            my_filter.white_list = saved_white
            my_filter.black_list = saved_black
            my_filter.set_priority_countries(saved_priority)
            my_filter.set_country_map(saved_map)


if __name__ == '__main__':
    unittest.main()

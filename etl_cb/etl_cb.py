import requests
import pandas as pd
from datetime import datetime, timedelta
import xml.etree.ElementTree as ET
from clickhouse_driver import Client

URL = 'http://www.cbr.ru/scripts/XML_daily.asp'
DATE = '01/01/2024'
CH_CLIENT = Client(
    host='158.160.116.58',  # IP-адрес сервера ClickHouse
    user='student',  # Имя пользователя для подключения
    password='dfqh89fhq8',  # Пароль для подключения
    database='sandbox'  # База данных, к которой подключаемся
)

# Функция для обеспечения идемпотентности данных
def check_and_delete_data(date, table_name, client):

    # Проверяем что таблица существует
    if not client.execute(f"EXISTS TABLE {table_name}")[0][0]:
      return  # Таблицы нет — просто выходим

    # Проверяем, есть ли данные за указанную дату
    query_check = f"SELECT COUNT(*) FROM {table_name} WHERE date = '{date}'"
    result = client.execute(query_check)

    # Если данные есть, удаляем их
    if result[0][0] > 0:
        query_delete = f"DELETE FROM {table_name} WHERE date = '{date}'"
        client.execute(query_delete)

def extract_data(url, date, s_file):
    r = requests.get(f'{url}?data_req={date}')

    with open(s_file, 'w', encoding='utf-8') as tmp_file:
        tmp_file.write(r.text)

def transform_data(s_file, csv_file, date):
    rows = list()

    parser = ET.XMLParser(encoding='utf-8')
    tree = ET.parse(s_file, parser=parser).getroot()
    
    for child in tree.findall("Valute"):
        num_code = child.find("NumCode").text  # Номер валюты
        char_code = child.find("CharCode").text  # Символьный код валюты
        nominal = child.find("Nominal").text  # Номинал валюты
        name = child.find("Name").text  # Название валюты
        value = child.find("Value").text  # Значение валюты

        # Добавляем полученные данные в список строк
        rows.append((num_code, char_code, nominal, name, value))
    
    data_frame = pd.DataFrame(
        rows, columns=["num_code", "char_code", "nominal", "name", "value"]
    )
    data_frame['date'] = date 
    data_frame.to_csv(csv_file, sep=",", encoding="utf-8", index=False)

def upload_to_clickhouse(csv_file, table_name, client):
    data_frame = pd.read_csv(csv_file)

    client.execute(f'CREATE TABLE IF NOT EXISTS {table_name} \
                   (num_code Int64, char_code String, nominal Int64, \
                   name String, value String, date String) ENGINE Log')
    
    client.execute(f'INSERT INTO {table_name} VALUES', data_frame.to_dict('records'))

def main():
    extract_data(URL, DATE, 'currency')

    transform_data('currency', 'currency.csv', DATE)

    upload_to_clickhouse(
        csv_file='currency.csv', 
        table_name='currency_data_kolibri', 
        client=CH_CLIENT)


if __name__ == '__main__':
    main()


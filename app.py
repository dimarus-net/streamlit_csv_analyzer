import io
import streamlit as st
import pandas as pd
import plotly.express as px

# Настройка страницы
st.set_page_config(
    page_title="Универсальный CSV Анализатор",
    page_icon="📊",
    layout="wide"
)

# Инициализация состояния сессии для хранения данных
if 'df' not in st.session_state:
    st.session_state.df = None
if 'file_name' not in st.session_state:
    st.session_state.file_name = None

# Заголовок приложения
st.title("📊 Универсальный инструмент для анализа CSV-файлов")
st.markdown("Загрузите любой CSV-файл для проведения быстрого разведочного анализа данных (EDA), расчета статистики и визуализации.")

# Функция загрузки данных с кэшированием для экономии ресурсов
@st.cache_data(show_spinner="Загрузка и обработка файла...")
def load_csv(uploaded_file):
    try:
        # Читаем первые байты для проверки кодировки (пробуем самые популярные)
        bytes_data = uploaded_file.read()
        uploaded_file.seek(0) # Сбрасываем указатель

        try:
            df = pd.read_csv(io.BytesIO(bytes_data), encoding='utf-8')
        except UnicodeDecodeError:
            df = pd.read_csv(io.BytesIO(bytes_data), encoding='cp1251')

        # Автоматическая попытка запарсить даты во всех строковых колонках
        for col in df.columns:
            if df[col].dtype == 'object':
                try:
                    # Если колонка успешно преобразуется в дату — сохраняем изменения
                    converted_date = pd.to_datetime(df[col], errors='raise')
                    # Проверяем, что это не просто числа, которые превратились в даты
                    if not pd.api.types.is_numeric_dtype(df[col]):
                        df[col] = converted_date
                except (ValueError, TypeError):
                    continue
        return df
    except Exception as e:
        st.error(f"Ошибка при чтении файла: {e}")
        return None

# Блок загрузки файла
st.sidebar.header("📁 Загрузка данных")
uploaded_file = st.sidebar.file_uploader("Выберите CSV-файл", type=["csv"])

# Логика обновления состояния сессии при смене файла
if uploaded_file is not None:
    if st.session_state.file_name != uploaded_file.name:
        st.session_state.df = load_csv(uploaded_file)
        st.session_state.file_name = uploaded_file.name
else:
    st.session_state.df = None
    st.session_state.file_name = None

# Основная логика приложения, если файл успешно загружен
if st.session_state.df is not None:
    df = st.session_state.df

    # Разделение колонок по типам для точной фильтрации в выпадающих списках
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    date_cols = df.select_dtypes(include=['datetime64', 'datetime']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category', 'boolean']).columns.tolist()
    all_cols = df.columns.tolist()

    # Просмотр данных
    st.header("📋 Содержимое файла")
    with st.expander("Показать интерактивную таблицу данных", expanded=True):
        st.write(f"Размерность данных: **{df.shape[0]}** строк, **{df.shape[1]}** колонок.")
        # Отображаем типы данных для пользователя
        types_df = pd.DataFrame(df.dtypes.astype(str), columns=["Тип данных"]).T
        st.dataframe(types_df, use_container_width=True)
        # Вывод самого датафрейма
        st.dataframe(df, use_container_width=True)

    # Создаем две колонки для Статистики и Графиков
    col_left, col_right = st.columns([1, 1])

    # Статистический анализ (Левая колонка)
    with col_left:
        st.header("📈 Статистический анализ")
        if not numeric_cols:
            st.warning("В данном файле не обнаружено числовых столбцов для расчета статистики.")
        else:
            selected_stat_col = st.selectbox(
                "Выберите числовой столбец для анализа:",
                options=numeric_cols,
                key="stat_selectbox"
            )

            if selected_stat_col:
                # Расчет метрик
                col_data = df[selected_stat_col].dropna()

                if not col_data.empty:
                    mean_val = col_data.mean()
                    median_val = col_data.median()
                    std_val = col_data.std()

                    # Красивый вывод метрик в ряд
                    m_col1, m_col2, m_col3 = st.columns(3)
                    m_col1.metric("Среднее значение", f"{mean_val:.4f}")
                    m_col2.metric("Медиана", f"{median_val:.4f}")
                    m_col3.metric("Ср. квадр. отклонение", f"{std_val:.4f}")

                    # График распределения для выбранной колонки
                    st.subheader(f"Распределение столбца '{selected_stat_col}'")
                    fig_dist = px.histogram(
                        df,
                        x=selected_stat_col,
                        marginal="box", # добавляет "ящик с усами" сверху
                        title=f"Гистограмма распределения для {selected_stat_col}",
                        labels={selected_stat_col: selected_stat_col, "count": "Количество"},
                        template="plotly_white"
                    )
                    st.plotly_chart(fig_dist, use_container_width=True)
                else:
                    st.error("Выбранный столбец содержит только пустые значения (NaN).")

    # Построение графиков пар столбцов (Правая колонка)
    with col_right:
        st.header("📊 Визуализация взаимосвязей")

        if len(all_cols) < 2:
            st.warning("Для построения парных графиков в таблице должно быть минимум 2 столбца.")
        else:
            # Выбор осей
            x_axis = st.selectbox("Ось X:", options=all_cols, index=0)
            # Фильтруем ось Y, чтобы автоматически предлагать в основном числовые данные
            y_options = numeric_cols if numeric_cols else all_cols
            y_axis = st.selectbox("Ось Y:", options=y_options, index=min(1, len(y_options)-1))

            # Выбор типа графика
            chart_type = st.radio(
                "Тип графика:",
                options=[
                    "Линейный график (Line Chart)",
                    "Диаграмма рассеяния (Scatter Plot)",
                    "Взаимное распределение (Density Heatmap)"
                ],
                horizontal=False
            )

            if x_axis and y_axis:
                try:
                    # Построение графика в зависимости от выбора пользователя
                    title_text = f"Зависимость {y_axis} от {x_axis}"

                    if "Линейный" in chart_type:
                        # Сортируем по оси X для корректного отображения линий (особенно важно для дат)
                        df_sorted = df.sort_values(by=x_axis)
                        fig = px.line(
                            df_sorted,
                            x=x_axis,
                            y=y_axis,
                            title=title_text,
                            template="plotly_white",
                            labels={x_axis: x_axis, y_axis: y_axis}
                        )
                    elif "рассеяния" in chart_type:
                        fig = px.scatter(
                            df,
                            x=x_axis,
                            y=y_axis,
                            title=title_text,
                            template="plotly_white",
                            labels={x_axis: x_axis, y_axis: y_axis}
                        )
                    else:
                        # График взаимного распределения значений двух столбцов
                        title_text = f"Матрица взаимного распределения плотности: {x_axis} и {y_axis}"
                        fig = px.density_heatmap(
                            df,
                            x=x_axis,
                            y=y_axis,
                            title=title_text,
                            marginal_x="histogram", # гистограмма распределения X на полях
                            marginal_y="histogram", # гистограмма распределения Y на полях
                            template="plotly_white",
                            labels={x_axis: x_axis, y_axis: y_axis}
                        )

                    # Корректное отображение дат на оси X, если это тип datetime
                    if x_axis in date_cols:
                        fig.update_layout(xaxis_title=f"{x_axis} (Временная шкала)")

                    # Вывод интерактивного графика Plotly
                    st.plotly_chart(fig, use_container_width=True)

                    # Кнопка для скачивания построенного графика в HTML-формате
                    # HTML сохраняет полную интерактивность графика (зум, подсказки) при открытии в браузере
                    html_buffer = io.StringIO()
                    fig.write_html(html_buffer, include_plotlyjs='cdn')
                    html_bytes = html_buffer.getvalue().encode()

                    st.download_button(
                        label="📥 Скачать график как интерактивный HTML",
                        data=html_bytes,
                        file_name=f"chart_{x_axis}_vs_{y_axis}.html",
                        mime="text/html"
                    )

                except Exception as chart_error:
                    st.error(f"Не удалось построить график для выбранной пары столбцов. Ошибка: {chart_error}")

else:
    # Начальный экран, если файл еще не загружен
    st.info("💡 Пожалуйста, загрузите CSV-файл на боковой панели слева, чтобы начать анализ.")

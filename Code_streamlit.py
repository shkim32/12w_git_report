import time
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
from bs4 import BeautifulSoup


# --- 크롤링 함수 정의 ---
def run_crawling():
    service = Service(ChromeDriverManager().install())
    options = webdriver.ChromeOptions()
    
    # 연결 오류 방지를 위한 설정
    user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    options.add_argument(f'user-agent={user_agent}')
    
    # ERR_CONNECTION_RESET 방지를 위해 가급적 Headless는 끄는 것을 권장하지만, 
    # 필요시 아래 주석을 해제하여 사용하세요.
    # options.add_argument('--headless') 
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')

    driver = webdriver.Chrome(service=service, options=options)
    driver.maximize_window()
    wait = WebDriverWait(driver, 15)

    all_data = []

    try:
        # 1. 사람인 수집
        driver.get("https://www.saramin.co.kr/")
        wait.until(EC.element_to_be_clickable((By.ID, "btn_search"))).click()
        search_input = wait.until(
            EC.presence_of_element_located((By.ID, "ipt_keyword_recruit"))
        )
        search_input.send_keys("데이터분석")
        driver.find_element(By.ID, "btn_search_recruit").click()
        time.sleep(3)

        soup = BeautifulSoup(driver.page_source, 'html.parser')
        saramin_items = soup.select('div.item_recruit')
        for item in saramin_items:
            company = item.select_one('strong.corp_name a').get_text(strip=True)
            recruit = item.select_one('h2.job_tit a span').get_text(strip=True)
            conditions = item.select('div.job_condition span')
            detail = "[" + ", ".join([c.get_text(strip=True) for c in conditions]) + "]"
            raw_url = item.select_one('h2.job_tit a')['href']
            url = f"https://www.saramin.co.kr{raw_url}"
            all_data.append(["Saramin", company, recruit, detail, url])

        # 2. 잡코리아 수집
        driver.get("https://www.jobkorea.co.kr/")
        time.sleep(2)
        webdriver.ActionChains(driver).send_keys(Keys.ESCAPE).perform()

        search_input = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div[cmdk-root] input"))
        )
        search_input.click()
        search_input.send_keys("데이터분석")
        search_btn = wait.until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, 
                 "div.display-flex.items-center.gap-8.h.position-absolute.right-16 button:nth-of-type(2)")
            )
        )
        driver.execute_script("arguments[0].click();", search_btn)
        time.sleep(3)

        soup = BeautifulSoup(driver.page_source, 'html.parser')
        job_list_container = soup.select_one('div[data-sentry-component="JobList"]')
        jobkorea_items = job_list_container.select('div[data-sentry-component="CardJob"]')

        for item in jobkorea_items:
            recruit_tag = item.select_one('div[class*="mb_space2"] span')
            company_tag = item.select_one('div[class*="mb_space2"] + a span')
            if company_tag and recruit_tag:
                company = company_tag.get_text(strip=True)
                recruit = recruit_tag.get_text(strip=True)

                details = [c.get_text(strip=True) for c in item.select('div[data-sentry-component="GrayChip"] span')]
                info_spans = item.select('div.Flex_direction_column__i0l0hl4 > div.Flex_align_center__i0l0hl8 span')
                for s in info_spans:
                    txt = s.get_text(strip=True)
                    if txt and txt != "•":
                        details.extend([t.strip() for t in txt.split(",")])
                detail_final = "[" + ", ".join(list(dict.fromkeys(details))) + "]"

                url_tag = item.select_one('div[class*="mb_space2"] a')
                url = url_tag['href'] if url_tag else ""
                if url and not url.startswith("http"):
                    url = f"https://www.jobkorea.co.kr{url}"
                all_data.append(["Job_Korea", company, recruit, detail_final, url])

    finally:
        driver.quit()

    return pd.DataFrame(all_data, columns=['Site', 'Col_Company', 'Col_Recruit', 'Col_detail', 'Col_url'])


# --- Streamlit UI 구성 ---
st.title("Title")

with st.container(border=True):
    if st.button("Recruit Searching"):
        with st.spinner("채용 정보를 수집 중입니다..."):
            df = run_crawling()

            # 1. 전체 데이터프레임 표시
            st.dataframe(df, use_container_width=True)

            # 2. 사이트별 통계 계산
            stats = df['Site'].value_counts().reset_index()
            stats.columns = ['Site', 'Count']
            stats['Ratio'] = (stats['Count'] / len(df) * 100).round(2)

            # 통계 표 크기 조정, 인덱스
            col_table, _ = st.columns([2, 3])
            with col_table:
                st.dataframe(stats, use_container_width=True)

            # 3. 시각화 (Pie Chart)
            st.write("### Recruitment Ratio")

            fig, ax = plt.subplots()
            colors = ['#0068c9', '#83c9ff'] # 사람인, 잡코리아

            ax.pie(
                stats['Count'],
                labels=None,
                autopct='%1.1f%%',
                startangle=90,
                colors=colors,
                counterclock=False
            )
            ax.axis('equal')

            ax.legend(
                labels=stats['Site'],
                loc="upper right",
                bbox_to_anchor=(1.2, 1)
            )

            st.pyplot(fig)
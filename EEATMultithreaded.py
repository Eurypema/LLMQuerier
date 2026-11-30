import openai
import os
import anthropic
import vertexai
import sys
import re # Package to search strings 
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from datetime import date
from bs4 import BeautifulSoup
import requests
from sentence_transformers import SentenceTransformer, util
import concurrent.futures
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

# from vertexai.generative_models import GenerativeModel, Part

#####################################################################################################
####### Permissions and Authentication
#####################################################################################################

GPT_API_KEY_PROJECT = os.environ["OPENAI_API_KEY"]
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
PERPLEXITY_API_KEY = os.environ["PERPLEXITY_API_KEY"]

# Define the scope
scope = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive"
]

# Path to your credentials JSON file
creds_path = os.environ["GOOGLE_APPLICATION_CREDENTIALS"]

# Load Google Docs credentials with scope
creds = Credentials.from_service_account_file(creds_path, scopes=scope)
docs_service = build('docs', 'v1', credentials=creds)
drive_service = build('drive', 'v3', credentials=creds)

#####################################################################################################
####### Web Scraper
#####################################################################################################

# Selenium requires user to have Chrome, so BeautifulSoup as backup

def get_html(url):
    options = Options()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument("start-maximized")
    options.add_argument("disable-infobars")
    options.add_argument("--disable-extensions")
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument("user-agent=Mozilla/5.0")
    options.binary_location = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

    try:
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        driver.get(url)
        print(f"Accessing {url}...")

        # Use explicit wait for body element
        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, 'body')))
        
        # Scroll down to load dynamic content
        last_height = driver.execute_script("return document.body.scrollHeight")
        while True:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
        
        body_text = driver.find_element(By.TAG_NAME, 'body').text
        driver.quit()

        if body_text:
            print(body_text)
            return body_text
        else:
            print("Failed to retrieve text.")
    
    except Exception as e:
        print(f"Selenium failed with error: {e}. Trying BeautifulSoup instead...")
        try:
            driver.quit()
        except:
            pass

    # Fall back to BeautifulSoup
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers)

        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            body_text = soup.select_one('article, main, .content') or soup.body.get_text("\n", strip=True)

            if body_text:
                return body_text
            else:
                print("Failed to retrieve main content.")
        else:
            print(f"Failed to retrieve webpage. Status code: {response.status_code}")
            
    except Exception as e:
        print(f"BeautifulSoup failed with error: {e}")


#####################################################################################################
####### Google Content Fetcher
#####################################################################################################

def fetch_google_doc_content(document_url):
    # Extract the document ID from the URL
    try:
        doc_id = document_url.split("/d/")[1].split("/")[0]
    except IndexError:
        print("Invalid Google Doc URL.")
        return None

    # Fetch document content using Google Docs API
    try:
        document = docs_service.documents().get(documentId=doc_id).execute()
        doc_content = document.get("body").get("content", [])
        
        # Extract the text content from the document
        text = ""
        for element in doc_content:
            if 'paragraph' in element:
                for text_run in element['paragraph']['elements']:
                    if 'textRun' in text_run:
                        text += text_run['textRun']['content']
        
        return text

    except Exception as e:
        print("Failed to retrieve the document:", e)
        return None

#####################################################################################################
####### Option Tree
#####################################################################################################

blogs_to_analyze = []  # List to store blogs for analysis

# Option Prompting 
while True: # Loops until a valid option is chosen
    option = input("Enter number corresponding to option: \n [1] URL \n [2] Pasted text input \n [3] Google Doc URL \n [4] Google Doc Multi-URL \n [5] Finished inputting\n [6] Exit \n")

    blog_content = ""
    blog_url = ""

    if option == "1":
        # webscrape
        blog_url = input("Enter URL to blogpost: ")
        blog_content = get_html(blog_url)
        if blog_content:
            blogs_to_analyze.append({"url": blog_url, "content": blog_content})
            print("Blog added for analysis.")
        else:
            print("Failed to retrieve content. Please try again.")
    elif option == "2":
        blog_content = input("Enter blogpost to analyze: ")
        blogs_to_analyze.append({"url": blog_url, "content": blog_content})
        print("Blog added for analysis.")
    elif option == "3":
        document_url = input("Enter Google Doc URL:")
        blog_content = fetch_google_doc_content(document_url)

        if blog_content:
            print("Document Content:")
            print(blog_content)

            blogs_to_analyze.append({"url": document_url, "content": blog_content})
            print("Blog added for analysis.")
        else:
            print("Failed to add the blog for analysis.")
    
    elif option == "4":
        document_url = input("Enter the Google Doc URL containing the list of URLs:")
        doc_content = fetch_google_doc_content(document_url)  # Fetch content from the Google Doc
        
        if doc_content:
            # Extract URLs from the document content using regex
            url_list = re.findall(r'(https?://\S+)', doc_content)
            
            for url in url_list:
                blog_content = ""
                
                # Detect if the URL is a Google Doc or standard HTML
                if "docs.google.com" in url:
                    blog_content = fetch_google_doc_content(url)
                else:
                    blog_content = get_html(url)
                
                if blog_content:
                    blogs_to_analyze.append({"url": url, "content": blog_content})
                    print(f"Blog content from {url} added for analysis.")
                else:
                    print(f"Failed to retrieve content from {url}. Please check the URL.")
                    
            print("All URLs from the Google Doc have been processed.")
        else:
            print("Failed to retrieve the Google Doc content. Please check the URL and permissions.")
    
    elif option == "5":
        print("Continuing to analysis of blogposts...")
        break

    elif option == "6":
        print("Terminating...")
        sys.exit()
    elif option == "urltest":
        blog_url = input("Enter URL to blogpost: ")
        blog_content = get_html(blog_url)
        sys.exit()
    elif option == "demogood":
        print("############### Demo mode ###############")
        blog_url = "https://cglife.com/blog/centering-the-patient-perspective-in-healthcare-communications/"
        blog_content = get_html(blog_url)
        break
    elif option == "demobad":
        print("############### Demo mode ###############")
        blog_url = "https://comprendia.com/2019/03/08/mitigating-social-media-risk-salvaging-linkedin-groups/"
        blog_content = get_html(blog_url)
        break
    elif option == "demoformav":
        print("############### Demo mode ###############")
        blog_content = demoformav
        break
    elif option == "scoringtest":
        summarized_content = scoringtest
        print(f"\nPrefiltered text:\n{summarized_content}\n")
        break
    else:
        print("Invalid option chosen.")


#####################################################################################################
####### Prompts
#####################################################################################################

# today = date.today()

error_prompt = "If there is nothing to evaluate, e.g. if the content is not a blogpost, output 'ERROR'. "

system_content_sine_error = """
You are an artificial intelligence assistant and you need to 
engage in a helpful, detailed, polite conversation with a user. 
You are tasked with evaluating blogposts according to Google's EEAT guidelines, i.e., 
Experience:
The content creator should have the necessary first-hand or life experience required for the topic.
Expertise:
The content should be created by someone with the appropriate knowledge or skills.
Authoritativeness:
The creator or website should be seen as an authority on the topic. This often comes from recognition by others in the field, including references, backlinks, or having a strong online presence in that area.
Trustworthiness:
The content and website should be reliable and credible. Trust is built by ensuring transparency, accuracy, and completeness. Websites should avoid misleading information, and e-commerce sites, for example, should have secure payment methods.
Please output as bullet points and focus only on producing actionable suggestions to improve. Do not praise or note what the blogpost is doing right, only what it is doing wrong. 
FOCUS ONLY ON THE BLOGPOST. DO NOT ASSESS SOURCES OR FAQS OR ANYTHING NOT DIRECTLY RELEVANT TO THE BLOGPOST. 
"""

system_content= f"{system_content_sine_error} + \n{error_prompt}"

user_content = f"Please provide suggestions on how to improve EEAT ranking: {blog_content}."

# The current date is, in year-month-day format, {today}, so assess the recency of provided sources in relation to this provided date.
# LLM checking of recency of sources is buggy and prone to hallucinations.

user_message = [
    {
        "role": "user",
        "content": (
            user_content
        ),
    }
]

messages = [
    {
        "role": "system",
        "content": (
            system_content
        ),
    },
    {
        "role": "user",
        "content": (
            user_content
        ),
    },
]

#####################################################################################################
####### Client Initialization
#####################################################################################################

gpt_project_client = openai.OpenAI(api_key=GPT_API_KEY_PROJECT)
   
anthropic_client = anthropic.Anthropic(
    # defaults to os.environ.get("ANTHROPIC_API_KEY")
    api_key = ANTHROPIC_API_KEY,
)

perplexity_client = openai.OpenAI(api_key=PERPLEXITY_API_KEY, base_url="https://api.perplexity.ai")


#####################################################################################################
####### GPT API Call
#####################################################################################################

def gpt_api_call(messages):
    try:

        complete_output = ""

        gpt_models=["gpt-4"]

        for m in gpt_models:
            gpt_response = gpt_project_client.chat.completions.create(
                model=m,
                messages=messages
            )

            # Extract the response content
            content = gpt_response.choices[0].message.content
            print(f"Output for {m}: \n {content}\n")
            complete_output += str(content)
            keyword = "ERROR"
            if re.search(rf"\b{keyword}\b", complete_output, re.IGNORECASE):
                sys.exit()
    except Exception as e:
        print(f"GPT API call failed: {e}")
        return "GPT API Error"


#####################################################################################################
####### Anthropic API Call
#####################################################################################################

def anthropic_api_call(messages):
    
    try:

        anthropic_models = ["claude-3-5-sonnet-20240620", "claude-3-opus-20240229", "claude-3-haiku-20240307"]

        # Filter out "system" role message to pass as top-level `system` parameter
        user_messages = [msg for msg in messages if msg["role"] != "system"]

        def call_anthropic(m):
            anthropic_response = anthropic_client.messages.create(
                model = m,
                max_tokens = 1024,
                system = system_content_sine_error,
                messages = user_messages,
            )
            # Convert response content to string if necessary
            response_str = str(anthropic_response.content)

            # Use regex to extract text within 'text' blocks or similar structures
            text_only = re.findall(r'TextBlock\(text="(.+?)"', response_str)
            
            # Join extracted texts if there are multiple blocks
            extracted_text = "\n".join(text_only)
            
            print(f"Output for {m}:\n{extracted_text}\n")
            return extracted_text
        
        with concurrent.futures.ThreadPoolExecutor() as executor:
            results = list(executor.map(call_anthropic, anthropic_models))
        
        return "\n".join(results)
    
    except Exception as e:
        print(f"Anthropic API call failed: {e}")
        return "Anthropic API Error"

#####################################################################################################
####### Perplexity API Call
#####################################################################################################

def perplexity_api_call(messages):
    try:
        # chat completion without streaming
        # models only allow for these three open-source models
        perplexity_models = ["llama-3.1-sonar-small-128k-online", "llama-3.1-sonar-large-128k-online", "llama-3.1-sonar-huge-128k-online"] #"mistral-7b-instruct", "llama-3.1-8b-instruct", "llama-3.1-70b-instruct"
        
        def call_perplexity(m):
            complete_output=""
            perplexity_response = perplexity_client.chat.completions.create(
                model=m,
                messages=messages,
            )
            # Extract the content from the response
            for choice in perplexity_response.choices:
                content = choice.message.content
                print(f"Output for {m}: \n {content}\n")
                complete_output += str(content)
            return complete_output
        
        with concurrent.futures.ThreadPoolExecutor() as executor:
            results = list(executor.map(call_perplexity, perplexity_models))

        return "\n".join(results)
    except Exception as e:
        print(f"Perplexity API call failed: {e}")
        return "Perplexity API Error"

#####################################################################################################
####### GPT Summarizer API Call
#####################################################################################################

def gpt_summarizer_api_call(complete_output):

    summarize_system_content= """
    You are an artificial intelligence assistant and you need to 
    engage in a helpful, detailed, polite conversation with a user. 
    You are tasked with gathering the bullet points of all actionable suggestions given by provided assessments of blogposts according to Google's EEAT guidelines and outputting all of the mentioned bullet points.
    Output as "Experience:", "Expertise:", "Authoritativeness:" and "Trustworthiness:". 
    For those bullet points that do not fall into any of the EEAT categories, label them as "Miscellaneous:"
    Please do not output bullet points that are semantically equivalent to one another.
    Please output in the format below:
    Experience:
    - bullet point 1
    - bullet point 2
    Expertise: 
    - bullet point 1
    - bullet point 2
    Authoritativeness:
    - bullet point 1
    Trustworthiness:
    - bullet point 1
    Miscellaneous:
    - bullet point 1
    """


    summarize_user_content = f"Gather and output all of the bulletpoints made in these assessments: {complete_output}. Please ensure that the bulletpoints outputted are unique and aren't semantically similar or equivalent."

    summarize_messages = [
        {
            "role": "system",
            "content": (
                summarize_system_content
            ),
        },
        {
            "role": "user",
            "content": (
                summarize_user_content
            ),
        },
    ]

    gpt_response = gpt_project_client.chat.completions.create(
        model="gpt-4",  
        messages=summarize_messages
    )

    # Extract the response content
    summarized_content = gpt_response.choices[0].message.content
    print(f"\n############### Pre-Filter ###############\n {summarized_content} \n #######################################\n")
    return summarized_content

#####################################################################################################
####### Unique Criticisms Filter
#####################################################################################################

def unique_criticism_filter(input_text):

    # Initialize sentence transformer model for semantic similarity checking
    model = SentenceTransformer('paraphrase-MiniLM-L6-v2')

    # Parse the input string into a dictionary by category
    criticism_dict = {
        "Experience": re.findall(r"Experience:\n(.*?)(?=\n\n|$)", input_text, re.DOTALL),
        "Expertise": re.findall(r"Expertise:\s*\n(.*?)(?=\n\n|$)", input_text, re.DOTALL),
        "Authoritativeness": re.findall(r"Authoritativeness:\s*\n(.*?)(?=\n\n|$)", input_text, re.DOTALL),
        "Trustworthiness": re.findall(r"Trustworthiness:\s*\n(.*?)(?=\n\n|$)", input_text, re.DOTALL),
        "Miscellaneous": re.findall(r"Miscellaneous:\s*\n(.*?)(?=\n\n|$)", input_text, re.DOTALL)
    }
    
    # Extract bullet points for each category
    for key, value in criticism_dict.items():
        if value:
            # Split by bullet points, clean up extra spaces or empty lines
            criticism_dict[key] = [crit.strip("- ").strip() for crit in value[0].splitlines() if crit.strip()]

    # Combine all criticisms across categories for deduplication
    combined_criticisms = [(category, criticism) for category, criticisms in criticism_dict.items() for criticism in criticisms]
    combined_texts = [criticism for _, criticism in combined_criticisms]
    
    # Deduplicate combined criticisms
    threshold = 0.95  # Adjust for stricter or laxer uniqueness
    unique_criticisms = []
    unique_embeddings = []
    unique_criticism_dict = {key: [] for key in criticism_dict.keys()}

    embeddings = model.encode(combined_texts)
    for i, (category, criticism) in enumerate(combined_criticisms):
        is_unique = True
        for unique_embedding in unique_embeddings:
            similarity = util.cos_sim(embeddings[i], unique_embedding)
            if similarity > threshold:
                is_unique = False
                break
        if is_unique:
            unique_criticisms.append((category, criticism))
            unique_embeddings.append(embeddings[i])
    
    # Repopulate unique criticisms back into their original categories
    for category, criticism in unique_criticisms:
        unique_criticism_dict[category].append(criticism)
    
    # Output unique criticisms by category
    print("Criticisms by Category:")
    for category, criticisms in unique_criticism_dict.items():
        print(f"{category}:")
        for crit in criticisms:
            print(f"- {crit}")
        print("\n")
    
    return unique_criticism_dict

#####################################################################################################
####### Multithreading
#####################################################################################################

def run_multithreading(messages):

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        
        # With future blocking
        """
        future_gpt = executor.submit(gpt_api_call)
        future_anthropic = executor.submit(anthropic_api_call)
        future_perplexity = executor.submit(perplexity_api_call)
        """

        # Use as_completed to process as soon as any thread finishes
        futures = [
            executor.submit(gpt_api_call, messages),
            executor.submit(anthropic_api_call, messages),
            executor.submit(perplexity_api_call, messages)
        ]

        complete_output = ""

        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()
                complete_output += f"{result} \n"
            except Exception as e:
                print(f"API call failed: {e}")

    return gpt_summarizer_api_call(complete_output)

#####################################################################################################
####### Main Analysis Loop for Each Blog
#####################################################################################################

# Dictionary to store results for each blog
results = {}

today = date.today()

for i, blog in enumerate(blogs_to_analyze):
    blog_content = blog["content"]
    
    # Prepare user content for the specific blog
    user_content = f"Please provide suggestions on how to improve EEAT ranking: {blog_content}. Note that today is {today}."
    
    # Messages for API calls
    messages = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_content},
    ]

    # Run multithreading to analyze blog
    summarized_content = run_multithreading(messages)
    
    # Filter for unique criticisms and calculate score
    unique_criticisms = unique_criticism_filter(summarized_content)
    
    # Store results for each blog
    results[f"Blog {i + 1}"] = {
        "url": blog.get("url", "Pasted content"),
        "unique_criticisms": unique_criticisms,
    }

#####################################################################################################
####### Output Results for Each Blog
#####################################################################################################

for blog_id, result in results.items():
    print(f"\nResults for {blog_id}:")
    print(f"URL: {result['url']}")
    print("Unique Criticisms:")
    for category, criticisms in result["unique_criticisms"].items():
        print(f"{category}:")
        for crit in criticisms:
            print(f"- {crit}")
    print("\n")


#####################################################################################################
####### Google Sheet Outputting
#####################################################################################################

# Create a new Google Doc
document = docs_service.documents().create(body={'title': 'Blog Criticisms'}).execute()
document_id = document['documentId']
print("Created Google Doc URL:", f"https://docs.google.com/document/d/{document_id}/edit")

# After creating the document, share it with your main Google account
drive_service.permissions().create(
    fileId=document_id,
    body={
        'type': 'user',
        'role': 'writer',
        'emailAddress': 'gtin@ucsd.edu'  # Replace with your Google account email
    }
).execute()


# Define content to insert into the document
requests = [
    {
        'insertText': {
            'location': {'index': 1},
            'text': "-"*80 + "\n\n"
        }
    }
]

# Loop over blogs and criticisms, adding them to the Google Doc
for blog_id, result in results.items():
    url = result["url"]
    experience = "\n- ".join(result["unique_criticisms"].get("Experience", []))
    expertise = "\n- ".join(result["unique_criticisms"].get("Expertise", []))
    authoritativeness = "\n- ".join(result["unique_criticisms"].get("Authoritativeness", []))
    trustworthiness = "\n- ".join(result["unique_criticisms"].get("Trustworthiness", []))
    miscellaneous = "\n- ".join(result["unique_criticisms"].get("Miscellaneous", []))

    # Add URL and contents, note that this thing works backwards for some reason.
    requests.extend([
        {'insertText': {'location': {'index': 1}, 'text': "Miscellaneous Criticisms:\n" + ("- " + miscellaneous + "\n\n" if miscellaneous else "None\n\n")}},
        {'insertText': {'location': {'index': 1}, 'text': "Trustworthiness Criticisms:\n" + ("- " + trustworthiness + "\n\n" if trustworthiness else "None\n\n")}},
        {'insertText': {'location': {'index': 1}, 'text': "Authoritativeness Criticisms:\n" + ("- " + authoritativeness + "\n\n" if authoritativeness else "None\n\n")}},
        {'insertText': {'location': {'index': 1}, 'text': "Experience Criticisms:\n" + ("- " + experience + "\n\n" if experience else "None\n\n")}},
        {'insertText': {'location': {'index': 1}, 'text': "Expertise Criticisms:\n" + ("- " + expertise + "\n\n" if expertise else "None\n\n")}},
        {'insertText': {'location': {'index': 1}, 'text': "URL: " + (url + "\n\n" if url else "None\n\n")}},
        {'insertText': {'location': {'index': 1}, 'text': "-"*80 + "\n\n"}}  # Add separator between blogs
    ])

# Execute batch request to add content to the document
docs_service.documents().batchUpdate(documentId=document_id, body={'requests': requests}).execute()
print("Data with criticisms successfully written to the Google Doc.")
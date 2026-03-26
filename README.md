# Online Cassinos Information Scrapper
This is a project developed as a freelance to acquire public information about online casinos. Despite all the information scraped through this program being publicly available, please double check if it complies with your country's privacy protection laws and do not distribute the information unlawfully. 

Users are strongly advised to:
- Verify local regulations regarding data collection and usage before running this program.
- Avoid storing, processing, or sharing any data that may be considered sensitive under applicable laws.
- Use this tool strictly for educational or research purposes, and never for activities that could violate privacy, intellectual property, or data protection rules.

By using this project, you acknowledge that you are solely responsible for ensuring compliance with the laws and regulations of your jurisdiction.

The program was made in Brazillian Portuguese and has the following functionalities:

> * Adquire Google Analytics information while building up a graphic to compare tags.
> * Scrap through certain social media websites to find posts and videos regarding the specific online cassino requested.
> * Make a deep analysis of those videos such as views, like counts and it's commentary if it has one.
> * Building of a downloadable CSV table regarding all of this info, while indexing an ID to each video for futher analysis.
> * The option to download the videos.

## Dependencies
The mainly used dependencies in this program were Streamlit, Pandas and Playwright:
> * Streamlit allowed to build a proper user interface for better usage.
> * As data and sheets were heavily requested, Pandas was used to better suit this necessity.
> * The main deal of this program was to scrap trough websites, so Playwright solved this issue.

Also, some other libraries were used for certain specific purposes like:
> * **YT_DLP**: With this, the program is able to download videos from the websites scrapped. This option can be toggled in the main menu.
> * **Pytrends**: This is used to make the bridge with Google Trends to collect data.  
> * **Spacy**: NLP library, used to classify videos in categories depending on the content of their commentary.
> * **TextBlob**: Along with Spacy, this library helps to categorize the "feelings" of commentaries. 

Some native libraries were used as well:
> * **re/json/typing/collections.Counter**: General utilitaries for regex, json manipulation, element count and others.
> * **asyncio / concurrent.futures**: Used to create async execution.
> * **time / sys**: Time and system manipulation tools as for saving files and getting the time a certain video was found.

## Project Structure
```
├── classificações/      # Folder where the JSON containing the scrapped info classifications is saved.
├── downloads/           # Folder where the videos are downloaded to.
├── classificacao.py     # The class that classifies the videos with categories and "feelings".
├── main.py              # Main file, where the Streamlit interface is build.
├── README.md            # Documentation
├── reclameaqui.py       # This class scrapes trough a website called "Reclame Aqui" - An issues report website. To check how many issues were solved or not of a certain online cassino.
├── tiktok.py            # The class that handles the tiktok scrapping.
└── youtube.py           # The class that handles the youtube scrapping.
```
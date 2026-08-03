 ![](assets/demo_low.gif)

# kando-steam-library
a utility to generate a kando menu for all of your recently played steam games.

It also creates an alpha-grouped submenus for all other games.

# Requirements
1. Get Kando from [Here](https://kando.menu/)
1. Create a plain text file called .env in the project root. In there you can specify three variables.

    Note: You can create a steam api key [here](https://steamcommunity.com/login/home/?goto=%2Fdev%2Fapikey).

        STEAM_API_KEY="ABCDEFG"
        STEAM_ID="123456789"
        MAIN_KANDO_CONFIG="C:\\Users\\NAME_OF_YOUR_USER\\AppData\\Roaming\\kando\\menus.json"
1. Your kando .json should have a submenu called "Game" with empty children. No need to copy this text, just create
it using the kando setup menu.
                  
                 {
                   "type": "submenu",
                   "name": "Game",
                   "icon": "\ud83c\udfae",
                   "iconTheme": "emoji",
                   "data": {},
                   "children": []
                 }

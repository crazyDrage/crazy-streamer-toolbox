TOOLBOX_ELEMENT.show({
 "boundingBox": {
  "width": 1920,
  "height": 1080
 },
 "configStates": [
  {
   "referenceId": "static",
   "categoryId": null,
   "displayName": "Always there",
   "triggers": [
    {
     "systemCondition": {},
     "userCondition": {}
    }
   ],
   "settings": {
    "compositeFields": {
     "Chat": {
      "type": "eventList",
      "media": [],
      "mimeType": "",
      "toolbox": {
       "list": {
        "count": 10,
        "gap": 8,
        "newest": "top",
        "stays": 0,
        "keep": true,
        "enter": "slide",
        "enter_seconds": 0.4,
        "entries": [
         {
          "event": "message",
          "on": true,
          "table": {
           "columns": 4,
           "rows": 2,
           "cells": [
            {
             "col": 0,
             "row": 0,
             "cols": 1,
             "rows": 2,
             "kind": "image",
             "text": "{user}: {message}",
             "file": "",
             "address": "{picture}",
             "style": {
              "width": "50.0px",
              "height": "50.0px",
              "textAlign": "left"
             },
             "emoji_dict": "",
             "emoji_size": 0,
             "hide_empty": false
            },
            {
             "col": 3,
             "row": 0,
             "cols": 1,
             "rows": 1,
             "kind": "text",
             "text": "{user}",
             "file": "",
             "address": "",
             "style": {
              "textAlign": "left",
              "alignSelf": "center"
             },
             "emoji_dict": "",
             "emoji_size": 0,
             "hide_empty": false
            },
            {
             "col": 1,
             "row": 1,
             "cols": 3,
             "rows": 1,
             "kind": "text",
             "text": "{message}",
             "file": "",
             "address": "",
             "style": {
              "alignSelf": "center"
             },
             "emoji_dict": "emoji_dict",
             "emoji_size": 30,
             "hide_empty": false
            },
            {
             "col": 2,
             "row": 0,
             "cols": 1,
             "rows": 1,
             "kind": "image",
             "text": "",
             "file": "",
             "address": "{role_icon}",
             "style": {
              "height": "25.0px",
              "width": "25.0px"
             },
             "emoji_dict": "",
             "emoji_size": 0,
             "hide_empty": true
            },
            {
             "col": 1,
             "row": 0,
             "cols": 1,
             "rows": 1,
             "kind": "image",
             "text": "",
             "file": "",
             "address": "{channel_icon}",
             "style": {
              "width": "25.0px",
              "height": "25.0px",
              "alignSelf": "center"
             },
             "emoji_dict": "",
             "emoji_size": 0,
             "hide_empty": true
            }
           ],
           "style": {
            "backgroundColor": "rgba(0, 0, 0, 0.6)",
            "borderRadius": "12px",
            "padding": "8px 14px",
            "color": "#ffffff",
            "fontFamily": "Verdana",
            "fontSize": "15.0px"
           }
          },
          "values": [
           {
            "name": "user",
            "aka": [
             "displayName"
            ],
            "default": ""
           },
           {
            "name": "message",
            "aka": [
             "text"
            ],
            "default": ""
           },
           {
            "name": "color",
            "aka": [
             "displayColor"
            ],
            "default": "#ffffff"
           },
           {
            "name": "role",
            "aka": [],
            "default": ""
           },
           {
            "name": "platform",
            "aka": [],
            "default": ""
           },
           {
            "name": "user_id",
            "aka": [
             "userId"
            ],
            "default": ""
           },
           {
            "name": "message_id",
            "aka": [
             "msgId"
            ],
            "default": ""
           },
           {
            "name": "picture",
            "aka": [],
            "default": ""
           },
           {
            "name": "emoji_dict",
            "aka": [],
            "default": ""
           },
           {
            "name": "role_icon",
            "aka": [],
            "default": ""
           },
           {
            "name": "channel",
            "aka": [],
            "default": ""
           },
           {
            "name": "shared",
            "aka": [],
            "default": "false"
           },
           {
            "name": "channel_icon",
            "aka": [],
            "default": ""
           }
          ]
         }
        ]
       }
      },
      "style": {
       "left": "1628px",
       "top": "0px",
       "width": "292px",
       "height": "363px"
      }
     }
    }
   }
  }
 ],
 "toolbox": {
  "top_first": true
 }
});
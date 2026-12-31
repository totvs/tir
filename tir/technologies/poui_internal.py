import re
import time
import pandas as pd
import inspect
import os
import random
import uuid
from functools import reduce
from selenium.webdriver.common.keys import Keys
from bs4 import BeautifulSoup, Tag
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import Select
import tir.technologies.core.enumerations as enum
from tir.technologies.core.log import Log
from tir.technologies.core.config import ConfigLoader
from tir.technologies.core.language import LanguagePack
from tir.technologies.core.third_party.xpath_soup import xpath_soup
from tir.technologies.core.psutil_info import system_info
from tir.technologies.core.base import Base
from tir.technologies.core.numexec import NumExec
from math import sqrt, pow
from selenium.common.exceptions import *
from datetime import datetime
from tir.technologies.core.logging_config import logger
import pathlib
import json
from typing import Dict, List, Union

def count_time(func):
    """
    Decorator to count the time spent in a function.
    """
    def wrapper(*args, **kwargs):
        starttime = time.time()
        result = func(*args, **kwargs)
        endtime = time.time()
        logger().debug(f"Time spent in {func.__name__}: {endtime - starttime}")
        return result
    return wrapper

class PouiInternal(Base):
    """
    Internal implementation of POUI class.

    This class contains all the methods defined to run Selenium Interface Tests on POUI.

    Internal methods should have the **[Internal]** tag and should not be accessible to the user.

    :param config_path: The path to the config file. - **Default:** "" (empty string)
    :type config_path: str
    :param autostart: Sets whether TIR should open browser and execute from the start. - **Default:** True
    :type: bool

    Usage:

    >>> # Inside __init__ method in Webapp class of main.py
    >>> def __init__(self, config_path="", autostart=True):
    >>>     self.__webapp = PouiInternal(config_path, autostart)
    """
    def __init__(self, config_path="", autostart=True):
        """
        Definition of each global variable:

        base_container: A variable to contain the layer element to be used on all methods.

        grid_check: List with fields from a grid that must be checked in the next LoadGrid call.

        grid_counters: A global counter of grids' last row to be filled.

        grid_input: List with fields from a grid that must be filled in the next LoadGrid call.

        used_ids: Dictionary of element ids and container already captured by a label search.
        """
        webdriver_exception = None

        try:
            super().__init__(config_path, autostart)
        except WebDriverException as e:
            webdriver_exception = e

        self.containers_selectors = {
            "SetButton" : ".tmodaldialog,.ui-dialog",
            "GetCurrentContainer": "body, po-page-default, po-page-detail, po-page-edit ,po-page-list ,po-page-slide, po-modal",
            "AllContainers": "body, .tmodaldialog, .ui-dialog, wa-dialog",
            "ClickImage": ".tmodaldialog",
            "BlockerContainers": ".tmodaldialog,.ui-dialog",
            "Containers": ".tmodaldialog,.ui-dialog"
        }
        self.base_container = 'body'

        self.grid_check = []
        self.grid_counters = {}
        self.grid_input = []
        self.down_loop_grid = False
        self.num_exec = NumExec()
        self.used_ids = {}
        self.tss = False
        self.restart_coverage = True
        self.grid_selectors= {
            "grid_containers": "po-table, kendo-grid"
        }

        self.parameters = []
        self.backup_parameters = []
        self.tree_base_element = ()
        self.tmenu_screen = None
        self.grid_memo_field = False
        self.range_multiplier = None
        self.elements_terms = {
            "input":"[class*='po-input'], thf-lookup, .po-search-input"
        }
        self.closed_user_guide_routines = []
        self.selected_routines_module = []
        
        if not Base.driver:
            Base.driver = self.driver

        if not Base.wait:
            Base.wait = self.wait

        if not Base.errors:
            Base.errors = self.errors

        if not self.config.smart_test and self.config.issue:
            self.check_mot_exec()

        if webdriver_exception:
            message = f"Wasn't possible execute Start() method: {next(iter(webdriver_exception.msg.split(':')), None)}"
            self.restart_counter = 3
            self.log_error(message)
            self.assertTrue(False, message)

    def service_process_bat_file(self):
        """
        [Internal]
        This method creates a batfile in the root path to kill the process and its children.
        """
        if self.config.smart_test:
            with open("firefox_task_kill.bat", "w", ) as firefox_task_kill:
                firefox_task_kill.write(f"taskkill /f /PID {self.driver.service.process.pid} /T")

    def program_screen(self, initial_program="", environment="", coverage=False):
        """
        [Internal]

        Fills the first screen of Protheus with the first program to run and the environment to connect.

        :param initial_program: The initial program to load
        :type initial_program: str
        :param environment: The environment to connect
        :type environment: str

        Usage:

        >>> # Calling the method
        >>> self.program_screen("SIGAADV", "MYENVIRONMENT")
        """
        if coverage:
            self.open_url_coverage(url=self.config.url, initial_program=initial_program, environment=self.config.environment)
        else:
            try_counter = 0
            self.wait_element(term='#inputStartProg', scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")
            self.wait_element(term='#inputEnv', scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")
            soup = self.get_current_DOM()

            logger().info("Filling Initial Program")
            start_prog_element = next(iter(soup.select("#inputStartProg")), None)
            if start_prog_element is None:
                self.restart_counter += 1
                message = "Couldn't find Initial Program input element."
                self.log_error(message)
                raise ValueError(message)

            start_prog = lambda: self.soup_to_selenium(start_prog_element)
            start_prog_value = self.get_web_value(start_prog())
            endtime = time.time() + self.config.time_out
            while (time.time() < endtime and (start_prog_value.strip() != initial_program.strip())):

                if try_counter == 0:
                    start_prog = lambda: self.soup_to_selenium(start_prog_element)
                else:
                    start_prog = lambda: self.soup_to_selenium(start_prog_element.parent)

                self.set_element_focus(start_prog())
                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                    Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                self.send_keys(start_prog(), initial_program)
                start_prog_value = self.get_web_value(start_prog())
                try_counter += 1 if(try_counter < 1) else -1
            
            if (start_prog_value.strip() != initial_program.strip()):
                self.restart_counter += 1
                message = "Couldn't fill Program input element."
                self.log_error(message)
                raise ValueError(message)

            logger().info("Filling Environment")
            env_element = next(iter(soup.select("#inputEnv")), None)
            if env_element is None:
                self.restart_counter += 1
                message = "Couldn't find Environment input element."
                self.log_error(message)
                raise ValueError(message)

            env = lambda: self.soup_to_selenium(env_element)
            env_value = self.get_web_value(env())
            endtime = time.time() + self.config.time_out
            try_counter = 0
            while (time.time() < endtime and (env_value.strip() != self.config.environment.strip())):

                if try_counter == 0:
                    env = lambda: self.soup_to_selenium(env_element)
                else:
                    env = lambda: self.soup_to_selenium(env_element.parent)

                self.set_element_focus(env())
                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                    Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                self.send_keys(env(), self.config.environment)
                env_value = self.get_web_value(env())
                try_counter += 1 if(try_counter < 1) else -1

            if (env_value.strip() != self.config.environment.strip()):
                self.restart_counter += 1
                message = "Couldn't fill Environment input element."
                self.log_error(message)
                raise ValueError(message)

            button = self.driver.find_element(By.CSS_SELECTOR, ".button-ok")
            self.click(button)

    def user_screen(self, admin_user = False):
        """
        [Internal]

        Fills the user login screen of Protheus with the user and password located on config.json.

        Usage:

        >>> # Calling the method
        >>> self.user_screen()
        """
        user_text = self.config.user_cfg if  admin_user and self.config.user_cfg else self.config.user
        password_text = self.config.password_cfg if admin_user and self.config.password_cfg else self.config.password

        if self.config.smart_test and admin_user and not self.config.user_cfg :
            user_text = "admin"
            password_text = "1234"

        self.twebview_context = True
        if not self.wait_element_timeout(term=".po-page-login-info-field .po-input",
        scrap_type=enum.ScrapType.CSS_SELECTOR, timeout=self.config.time_out * 3,main_container='body'):
            self.reload_user_screen()

        self.set_multilanguage()

        try_counter = 0
        soup = self.get_current_DOM()

        logger().info("Filling User")

        try:
            user_element = next(iter(soup.select(".po-page-login-info-field .po-input")), None)
        
            if user_element is None:
                self.restart_counter += 1
                message = "Couldn't find User input element."
                self.log_error(message)
                raise ValueError(message)

            user = lambda: self.soup_to_selenium(user_element)
            user_value = self.get_web_value(user())
        except AttributeError as e:
            self.log_error(str(e))
            raise AttributeError(e)
            
        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and (user_value.strip() != user_text.strip())):

            if try_counter == 0:
                user = lambda: self.soup_to_selenium(user_element)
            else:
                user = lambda: self.soup_to_selenium(user_element.parent)

            self.set_element_focus(user())
            self.wait_until_to(expected_condition="element_to_be_clickable", element = user_element, locator = By.XPATH, timeout=True)
            self.double_click(user())
            self.send_keys(user(), user_text)
            self.send_keys(user(), Keys.TAB)
            user_value = self.get_web_value(user())
            try_counter += 1 if(try_counter < 1) else -1

        if (user_value.strip() != user_text.strip()):
            self.restart_counter += 1
            message = "Couldn't fill User input element."
            self.log_error(message)
            raise ValueError(message)

        logger().info("Filling Password")
        
        password_element = next(iter(soup.select(".po-input-icon-right")), None)

        if password_element is None:
            self.restart_counter += 1
            message = "Couldn't find User input element."
            self.log_error(message)
            raise ValueError(message)

        password = lambda: self.soup_to_selenium(password_element)
        password_value = self.get_web_value(password())
        endtime = time.time() + self.config.time_out
        try_counter = 0
        while (time.time() < endtime and not password_value.strip() and self.config.password != ''):

            if try_counter == 0:
                password = lambda: self.soup_to_selenium(password_element)
            else:
                password = lambda: self.soup_to_selenium(password_element.parent)

            self.set_element_focus(password())
            self.wait_until_to( expected_condition="element_to_be_clickable", element = password_element, locator = By.XPATH, timeout=True)
            self.click(password())
            self.send_keys(password(), Keys.HOME)
            self.send_keys(password(), password_text)
            self.send_keys(password(), Keys.TAB)
            password_value = self.get_web_value(password())
            try_counter += 1 if(try_counter < 1) else -1
        
        if not password_value.strip() and self.config.password != '':
            self.restart_counter += 1
            message = "Couldn't fill User input element."
            self.log_error(message)
            raise ValueError(message)

        button_element = next(iter(list(filter(lambda x: self.language.enter in x.text, soup.select("button")))), None)
        if button_element is None:
            self.restart_counter += 1
            message = "Couldn't find Enter button."
            self.log_error(message)
            raise ValueError(message)

        button = lambda: self.driver.find_element(By.XPATH, xpath_soup(button_element))
        self.click(button())

    def reload_user_screen(self):
        """
        [Internal]

        Refresh the page - retry load user_screen
        """

        self.driver_refresh()

        if self.config.coverage:
            self.driver_get(url=f"{self.config.url}/?StartProg=CASIGAADV&A={self.config.initial_program}&Env={self.config.environment}")

        if not self.config.skip_environment and not self.config.coverage:
            self.program_screen(self.config.initial_program)

        self.wait_element_timeout(term="[name='cGetUser'] > input",
         scrap_type=enum.ScrapType.CSS_SELECTOR, timeout = self.config.time_out , main_container='body')

    def environment_screen(self, change_env=False):
        """
        [Internal]

        Fills the environment screen of Protheus with the values passed on the Setup method.
        Used to fill the fields triggered by the ChangeEnvironment method as well.

        :param change_env: Boolean if the method is being called by ChangeEnvironment. - **Default:** False
        :type change_env: bool

        Usage:

        >>> # Calling the method
        >>> self.environment_screen()
        """
        twebview = True
        if not self.config.date:
            self.config.date = datetime.today().strftime('%d/%m/%Y')

        if change_env:
            label = self.language.confirm
            container = "body"
            if self.config.new_home:
                twebview=False
        else:
            label = self.language.enter
            container = ".twindow"


        shadow_root = not self.config.poui_login

        self.filling_date(shadow_root=shadow_root, container=container)

        self.filling_group(shadow_root=shadow_root, container=container)

        self.filling_branch(shadow_root=shadow_root, container=container)

        self.filling_environment(shadow_root=shadow_root, container=container)

        if self.config.poui_login:
            buttons = self.filter_displayed_elements(
                self.web_scrap(label, scrap_type=enum.ScrapType.MIXED, optional_term="button", main_container="body",
                               twebview=True),
                True, twebview=True)
        else:
            optional_term = "wa-button" if self.webapp_shadowroot(shadow_root=shadow_root) else "button"
            if self.webapp_shadowroot(shadow_root=shadow_root):
                buttons = self.web_scrap(term=f"[caption*={label}]", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                         main_container='body', optional_term=optional_term, twebview=False)
            else:
                buttons = self.web_scrap(label, scrap_type=enum.ScrapType.MIXED, optional_term=optional_term, second_term='button', main_container="body")

            buttons = list(filter(lambda x: self.element_is_displayed(x, twebview), buttons ))

        if len(buttons) > 1:
            button_element = buttons.pop()
        else:
            button_element = next(iter(buttons), None) if buttons else None

        button = lambda: self.soup_to_selenium(button_element, twebview=twebview)

        if not change_env and not button:
            self.restart_counter += 1
            message = f"Couldn't find {label} button."
            self.log_error(message)
            raise ValueError(message)

        if self.config.poui_login:
            self.switch_to_iframe()

        click = 1
        if self.config.poui_login:
            num_of_trying = 0
            max_num_of_trying = 5

            self.switch_to_iframe()
            logger().info('Clicking on Button')

            while max_num_of_trying >= num_of_trying:
                try:
                    self.click(button(), enum.ClickType(click))
                    time.sleep(1)
                except:
                    logger().info('Button click completed')
                    break
                num_of_trying += 1
        else:
            endtime = time.time() + self.config.time_out
            while time.time() < endtime and self.element_is_displayed(button(), twebview):
                logger().info('Clicking on Button')
                self.click(button(), enum.ClickType(click))
                time.sleep(2)
                click += 1
                if click == 4:
                    click = 1

        if not self.config.poui_login:
            if self.webapp_shadowroot(shadow_root=shadow_root):
                self.wait_element_timeout(term=self.language.database, scrap_type=enum.ScrapType.MIXED, timeout = 120, optional_term='wa-text-view', main_container="body", presence=False)
            else:
                self.wait_element(term=self.language.database, scrap_type=enum.ScrapType.MIXED, presence=False,
                                  optional_term="input", main_container=container)
        else:
            self.driver.switch_to.default_content()
            self.config.poui_login = False

        self.driver.switch_to.default_content()


    def filling_environment(self, shadow_root=None, container=None):
        """
        [Internal]
        """
        if not self.config.poui_login and self.config.new_home:
            self.driver.switch_to.default_content()
        elif self.config.poui_login:
            self.switch_to_iframe()

        click_type = 1
        env_value = ''
        environment_element = None
        enable = True
        endtime = time.time() + self.config.time_out / 2
        while (time.time() < endtime and env_value.strip() != self.config.module.strip() and enable):

            if self.config.poui_login:
                environment_elements = self.web_scrap(term=self.language.environment, main_container='body',
                                                      scrap_type=enum.ScrapType.TEXT, twebview=True)

                if environment_elements:
                    environment_element = next(iter(environment_elements))
                    environment_element = environment_element.find_parent('pro-system-module-lookup')
                    environment_element = next(iter(environment_element.select('input')), None)
            else:
                if self.webapp_shadowroot(shadow_root=shadow_root):
                    environment_elements = self.web_scrap(term="[name='cAmb']", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                          main_container='body',
                                                          optional_term='wa-text-input', twebview=False)
                else:
                    environment_elements = self.web_scrap(term="[name='cAmb'] input",
                                                          scrap_type=enum.ScrapType.CSS_SELECTOR, label=True,
                                                          main_container=container)

                if environment_elements:
                    if len(environment_elements) > 1:
                        environment_element = environment_elements.pop()
                    else:
                        environment_element = next(iter(environment_elements), None)

            if environment_element:
                env = lambda: self.soup_to_selenium(environment_element)

                if self.config.poui_login:
                    self.switch_to_iframe()
                    enable = env().is_enabled()
                else:
                    enable = ("disabled" not in environment_element.parent.attrs[
                        "class"] and env().is_enabled()) and not env().get_attribute('disabled')

                if enable:
                    if self.config.poui_login:
                        self.switch_to_iframe()

                    logger().info(f'Filling Environment: "{self.config.module}"')
                    self.click(env(), click_type=enum.ClickType(click_type))
                    ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(
                        Keys.CONTROL).perform()
                    ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                        Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                    self.send_keys(env(), self.config.module)
                    env_value = self.get_web_value(env())
                    if self.config.poui_login:
                        ActionChains(self.driver).send_keys(Keys.TAB).perform()
                    time.sleep(1)
                    self.close_warning_screen()

                    time.sleep(1)
                    click_type += 1
                    if click_type > 3:
                        click_type = 1


    def filling_date(self, shadow_root=None, container=None):
        """
        [Internal]
        """
        d = self.config.data_delimiter
        if not self.config.date:
            self.config.date = datetime.today().strftime(f'%d{d}%m{d}%Y')

        if not self.config.poui_login and self.config.new_home:
            self.driver.switch_to.default_content()
        elif self.config.poui_login:
            self.switch_to_iframe()

        click_type = 1
        send_type = 1
        base_date_value = ''
        group_bs = None
        datepicker_main = None

        endtime = time.time() + self.config.time_out / 2
        while (time.time() < endtime and (base_date_value.strip() != self.config.date.strip())):

            if self.config.poui_login:
                base_dates = self.web_scrap(term=".po-datepicker", main_container='body',
                                            scrap_type=enum.ScrapType.CSS_SELECTOR, twebview=True)
            else:
                if self.webapp_shadowroot(shadow_root=shadow_root):
                    base_dates = self.web_scrap(term="[name='dDataBase'], [name='__dInfoData']",
                                                scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                main_container='body',
                                                optional_term='wa-text-input', twebview=False)
                    if not group_bs:
                        group_bs = self.group_element(shadow_root, container)
                        if group_bs:
                            group_element = lambda: self.soup_to_selenium(group_bs)
                            group_value = self.get_web_value(group_element())
                else:
                    base_dates = self.web_scrap(term="[name='dDataBase'] input, [name='__dInfoData'] input",
                                                scrap_type=enum.ScrapType.CSS_SELECTOR, label=True,
                                                main_container=container)

            if base_dates:
                if len(base_dates) > 1:
                    base_date = base_dates.pop()
                else:
                    base_date = next(iter(base_dates), None)

                if base_date:
                    if self.webapp_shadowroot() and not self.config.poui_login:
                        date = lambda: self.execute_js_selector('input', self.soup_to_selenium(base_date, twebview=False), get_all=False)
                        datepicker_is_valid =lambda: True
                    else:
                        date = lambda: self.soup_to_selenium(base_date)
                        datepicker_main = base_date.find_parent('po-datepicker')
                        if datepicker_main:
                            datepicker_element = self.soup_to_selenium(datepicker_main)
                            datepicker_is_valid = lambda: self.poui_datepicker_is_valid(datepicker_element)

                    logger().info(f'Filling Date: "{self.config.date}"')

                    for i in range(3):
                        self.click(date(), click_type=enum.ClickType(click_type))
                        ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                        ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                            Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()

                        self.try_send_keys(date, self.config.date, try_counter=send_type)

                        base_date_value = self.merge_date_mask(self.config.date, self.get_web_value(date()))
                        if self.config.poui_login:
                            ActionChains(self.driver).send_keys(Keys.TAB * 2).perform()

                        time.sleep(1)
                        send_type += 1
                        if send_type > 3:
                            send_type = 1

                        if base_date_value.strip() == self.config.date.strip() and datepicker_is_valid():
                            break

                        if not self.is_active_element(date()) and click_type == 3:
                            self.filling_group(shadow_root, container, group_value)

                click_type += 1
                if click_type > 3:
                    click_type = 1


    def merge_date_mask(self, base_date, date):

        d = self.config.data_delimiter
        pattern_1 = (r"\d{2}*\d{2}*\d{4}").replace("*", d)
        pattern_2 = (r"\d{2}*\d{2}*\d{2}").replace("*", d)

        match1 = re.match(pattern_1, base_date)
        match2 = re.match(pattern_2, base_date)


        if match1:
            return date
        elif match2:
            split_date = date.split(d)
            return f"{split_date[0]}{d}{split_date[1]}{d}{split_date[-1][-2:]}"


    def group_element(self, shadow_root, container):

        if self.config.poui_login:
            group_elements = self.web_scrap(term=self.language.group, main_container='body',
                                            scrap_type=enum.ScrapType.TEXT, twebview=True)

            if group_elements:
                group_element = next(iter(group_elements))
                group_element = group_element.find_parent('pro-company-lookup')
                return next(iter(group_element.select('input')), None)
        else:
            if self.webapp_shadowroot(shadow_root=shadow_root):
                group_elements = self.web_scrap(term="[name='cGroup'], [name='__cGroup']",
                                                scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                main_container='body',
                                                optional_term='wa-text-input', twebview=False)
            else:
                group_elements = self.web_scrap(term="[name='cGroup'] input, [name='__cGroup'] input",
                                                scrap_type=enum.ScrapType.CSS_SELECTOR, label=True,
                                                main_container=container)

            if group_elements:
                if len(group_elements) > 1:
                    return group_elements.pop()
                else:
                    return next(iter(group_elements), None)


    def filling_group(self, shadow_root=None, container=None, group_value=''):
        """
        [Internal]
        """

        if not self.config.poui_login and self.config.new_home:
            self.driver.switch_to.default_content()
        elif self.config.poui_login:
            self.switch_to_iframe()

        click_type = 1
        group_current_value = ''
        if group_value:
            group_value = group_value
        else:
            group_value = self.config.group

        endtime = time.time() + self.config.time_out / 2
        while (time.time() < endtime and (group_current_value.strip() != group_value.strip())):

            group_element = self.group_element(shadow_root, container)

            if group_element:
                group = lambda: self.soup_to_selenium(group_element)

                if self.config.poui_login:
                    self.switch_to_iframe()

                logger().info(f'Filling Group: "{group_value}"')
                self.click(group(), click_type=enum.ClickType(click_type))
                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                    Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                self.send_keys(group(), group_value)
                group_current_value = self.get_web_value(group())
                if self.config.poui_login:
                    ActionChains(self.driver).send_keys(Keys.TAB).perform()

                time.sleep(1)
                click_type += 1
                if click_type > 3:
                    click_type = 1

        if not self.config.group:
            poui_iframe = True if self.config.poui_login else False
            group_content =  self.get_web_value(self.soup_to_selenium(self.group_element(shadow_root, container), twebview=poui_iframe))
            if group_content:
                self.config.group = group_content
            else:
                self.log_error(f'Please, fill group parameter in Setup() method')


    def filling_branch(self, shadow_root=None, container=None):
        """
        [Internal]
        """

        if not self.config.poui_login and self.config.new_home:
            self.driver.switch_to.default_content()
        elif self.config.poui_login:
            self.switch_to_iframe()

        click_type = 1
        branch_value = ''
        endtime = time.time() + self.config.time_out / 2
        while (time.time() < endtime and (branch_value.strip() != self.config.branch.strip())):

            if self.config.poui_login:
                branch_elements = self.web_scrap(term=self.language.branch, main_container='body',
                                                 scrap_type=enum.ScrapType.TEXT, twebview=True)

                if branch_elements:
                    branch_element = next(iter(branch_elements))
                    branch_element = branch_element.find_parent('pro-branch-lookup')
                    branch_element = next(iter(branch_element.select('input')), None)
            else:
                if self.webapp_shadowroot(shadow_root=shadow_root):
                    branch_elements = self.web_scrap(term="[name='cFil'], [name='__cFil']",
                                                     scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                     main_container='body',
                                                     optional_term='wa-text-input', twebview=False)
                else:
                    branch_elements = self.web_scrap(term="[name='cFil'] input, [name='__cFil'] input",
                                                     scrap_type=enum.ScrapType.CSS_SELECTOR, label=True,
                                                     main_container=container)

                if branch_elements:
                    if len(branch_elements) > 1:
                        branch_element = branch_elements.pop()
                    else:
                        branch_element = next(iter(branch_elements), None)

            if branch_element:
                branch = lambda: self.soup_to_selenium(branch_element)

                if self.config.poui_login:
                    self.switch_to_iframe()

                logger().info(f'Filling Branch: "{self.config.branch}"')
                self.click(branch(), click_type=enum.ClickType(click_type))
                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                    Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                self.send_keys(branch(), self.config.branch)
                branch_value = self.get_web_value(branch())
                if self.config.poui_login:
                    ActionChains(self.driver).send_keys(Keys.TAB).perform()

                time.sleep(1)
                click_type += 1
                if click_type > 3:
                    click_type = 1


    def change_environment_element_home_screen(self):
        """
        [Internal]

        This method wait the element to perform ChangeEnvirionmentm return a soup element.

        Usage:

        >>> # Calling the method:
        >>> self.change_environment_element_home_screen()
        """
        endtime = time.time() + self.config.time_out
        while time.time() < endtime:
            if self.config.new_home:
                if self.wait_element_timeout(term=self.language.database, scrap_type=enum.ScrapType.MIXED,
                                             timeout=1, optional_term="wa-button", main_container="body", twebview=False):
                    return next(iter(self.web_scrap(term=self.language.database, scrap_type=enum.ScrapType.MIXED,
                                     optional_term="wa-button", main_container="body", twebview=False)), None)
            else:
                if self.wait_element_timeout(term=self.language.change_environment, scrap_type=enum.ScrapType.MIXED, timeout = 1, optional_term="button", main_container="body"):
                    return next(iter(self.web_scrap(term=self.language.change_environment, scrap_type=enum.ScrapType.MIXED, optional_term="button", main_container="body")), None)
                elif self.wait_element_timeout(term=".tpanel > .tpanel > .tbutton", scrap_type=enum.ScrapType.CSS_SELECTOR, timeout = 1, main_container="body"):
                    tbuttons = self.filter_displayed_elements(self.web_scrap(term=".tpanel > .tpanel > .tbutton", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body"), True)
                    element = next(iter(list(filter(lambda x: 'TOTVS' in x.text, tbuttons))), None)
                    if element:
                        return element

        return False

    def ChangeUser(self, user, password, initial_program = "", date='', group='', branch=''):
        """
        Change the user then init protheus on home page.

        :param initial_program: The initial program to load. - **Default:** "" (previous initial_program)
        :type initial_program: str
        :param date: The date to fill on the environment screen. - **Default:** "" (previous date)
        :type date: str
        :param group: The group to fill on the environment screen. - **Default:** "previous date group"
        :type group: str
        :param branch: The branch to fill on the environment screen. - **Default:** "previous branch"
        :type branch: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.ChangeUser("userTest", "a", "SIGAFAT", "18/08/2018", "T1", "D MG 01 ")
        >>> #------------------------------------------------------------------------
        >>> # Calling the method:
        >>> oHelper.ChangeUser(user="user08", password="8" )
        >>> #------------------------------------------------------------------------
        """
        if not user and not password:
            self.log_error("You must enter a user and a password to use ChangeUser!")
            return

        initial_program = self.config.initial_program if not self.config.initial_program else initial_program
        date = self.config.date if not self.config.date else date
        group = self.config.group if not self.config.group else group
        branch = self.config.branch if not self.config.branch else branch

        self.config.user = user
        self.config.password = password

        self.driver.refresh()
        logger().info(f"Change to the user: {user}")
        self.Setup(initial_program, date, group, branch)

    def close_modal(self):
        """
        [Internal]

        This method closes the modal in the opening screen.

        Usage:

        >>> # Calling the method:
        >>> self.close_modal()
        """
        soup = self.get_current_DOM()
        modals = self.zindex_sort(soup.select(".tmodaldialog"), True)
        if modals and self.element_exists(term=".tmodaldialog .tbrowsebutton", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body", check_error = False):
            buttons = modals[0].select(".tbrowsebutton")
            if buttons:
                close_button = next(iter(list(filter(lambda x: x.text == self.language.close, buttons))), None)
                time.sleep(0.5)
                selenium_close_button = lambda: self.driver.find_element(By.XPATH, xpath_soup(close_button))
                if close_button:
                    try:
                        self.wait_until_to( expected_condition = "element_to_be_clickable", element = close_button , locator = By.XPATH)
                        self.click(selenium_close_button())
                    except:
                        pass

    def close_coin_screen(self):
        """
        [Internal]

        Closes the coin screen.

        Usage:

        >>> # Calling the method:
        >>> self.close_coin_screen()
        """

        from tir.technologies.core.events import emit
        emit('webapp.close_coin_screen')
        return

        soup = self.get_current_DOM()
        modals = self.zindex_sort(soup.select(".tmodaldialog"), True)
        if modals and self.element_exists(term=self.language.coins, scrap_type=enum.ScrapType.MIXED,
         optional_term=".tmodaldialog > .tpanel > .tsay", main_container="body", check_error = False):
            self.SetButton(self.language.confirm)

    def close_coin_screen_after_routine(self):
        """
        [internal]
        This method is responsible for closing the "coin screen" that opens after searching for the routine
        """
        endtime = time.time() + self.config.time_out

        self.wait_element_timeout(term=".workspace-container", scrap_type=enum.ScrapType.CSS_SELECTOR,
            timeout = self.config.time_out, main_container="body", check_error = False)

        tmodaldialog_list = []

        while(time.time() < endtime and not tmodaldialog_list):
            try:
                soup = self.get_current_DOM()
                tmodaldialog_list = soup.select('.tmodaldialog')

                self.wait_element_timeout(term=self.language.coins, scrap_type=enum.ScrapType.MIXED,
                 optional_term=".tsay", timeout=10, main_container = "body", check_error = False)
                 
                tmodal_coin_screen = next(iter(self.web_scrap(term=self.language.coins, scrap_type=enum.ScrapType.MIXED,
                    optional_term=".tmodaldialog > .tpanel > .tsay", main_container="body", check_error = False, check_help = False)), None)

                if tmodal_coin_screen and tmodal_coin_screen in tmodaldialog_list:
                    tmodaldialog_list.remove(tmodal_coin_screen.parent.parent)
                    
                self.close_coin_screen()
                
            except Exception as e:
                logger().exception(str(e))

    def close_warning_screen(self):
        """
        [Internal]
        Closes the warning screen.

        Usage:
        >>> # Calling the method:
        >>> self.close_warning_screen()
        """

        from tir.technologies.core.events import emit
        emit('webapp.close_warning_screen')
        return

        soup = self.get_current_DOM()
        modals = self.zindex_sort(soup.select(".ui-dialog"), True)
        if modals and self.element_exists(term=self.language.warning, scrap_type=enum.ScrapType.MIXED,
         optional_term=".ui-dialog > .ui-dialog-titlebar", main_container="body", check_error = False):
            self.set_button_x()

    def set_button_x(self, position=1, check_error=True):

        from tir.technologies.core.events import emit
        emit('webapp.set_button_x')
        return
    
        position -= 1
        term_button = ".ui-button.ui-dialog-titlebar-close[title='Close'], img[src*='fwskin_delete_ico.png'], img[src*='fwskin_modal_close.png']"
        wait_button = self.wait_element(term=term_button, scrap_type=enum.ScrapType.CSS_SELECTOR, position=position, check_error=check_error)
        soup = self.get_current_DOM() if not wait_button else self.get_current_container()

        close_list = soup.select(term_button)
        if not close_list:
            self.log_error(f"Element not found")
        if len(close_list) < position+1:
            self.log_error(f"Element x position: {position} not found")
        if position == 0:
            element_soup = close_list.pop()
        else:
            element_soup = close_list.pop(position)
        element_selenium = self.soup_to_selenium(element_soup)
        self.scroll_to_element(element_selenium)
        self.wait_until_to( expected_condition = "element_to_be_clickable", element = element_soup, locator = By.XPATH )
        
        self.click(element_selenium)
        
    def close_warning_screen_after_routine(self):
        """
        [internal]
        This method is responsible for closing the "warning screen" that opens after searching for the routine
        """
        endtime = time.time() + self.config.time_out

        self.wait_element_timeout(term=".workspace-container", scrap_type=enum.ScrapType.CSS_SELECTOR,
            timeout = self.config.time_out, main_container="body", check_error = False)

        uidialog_list = []

        while(time.time() < endtime and not uidialog_list):
            try:
                soup = self.get_current_DOM()
                uidialog_list = soup.select('.ui-dialog')

                self.wait_element_timeout(term=self.language.warning, scrap_type=enum.ScrapType.MIXED,
                 optional_term=".ui-dialog-titlebar", timeout=10, main_container = "body", check_error = False)
                 
                tmodal_warning_screen = next(iter(self.web_scrap(term=self.language.warning, scrap_type=enum.ScrapType.MIXED,
                    optional_term=".ui-dialog > .ui-dialog-titlebar", main_container="body", check_error = False, check_help = False)), None)

                if tmodal_warning_screen and tmodal_warning_screen in uidialog_list:
                    uidialog_list.remove(tmodal_warning_screen.parent.parent)
                    
                self.close_warning_screen()
                
            except Exception as e:
                logger().exception(str(e))

    def close_resolution_screen(self):
        """
        [Internal]

        Closes the Alert of resolution screen.

        Usage:

        >>> # Calling the method:
        >>> self.close_resolution_screen()
        """
        endtime = time.time() + self.config.time_out
        container = self.get_current_container()
        while (time.time() < endtime and container and self.element_exists(term="img[src*='fwskin_alert_ico.png']", scrap_type=enum.ScrapType.CSS_SELECTOR)):
            self.SetButton(self.language.close)
            time.sleep(1)
        self.wait_element_timeout(term="[name='cGetUser']", scrap_type=enum.ScrapType.CSS_SELECTOR, timeout = self.config.time_out, main_container='body')

    def set_log_info(self):
        """
        [Internal]
        Fills the log information needed by opening the About page.

        Usage:

        >>> # Calling the method:
        >>> self.set_log_info()
        """

        logger().info('Getting log info')

        self.escape_to_main_menu()

        logger().debug('Clicking on dots icon')
        self.switch_to_header_iframe()
        soup = BeautifulSoup(self.driver.page_source, "html.parser")
        dots_icon = next(iter(soup.select('.an-dots-three-vertical')), None)
        self.click(self.soup_to_selenium(dots_icon), click_type=enum.ClickType(2))
        time.sleep(0.5)

        logger().debug(f'Clicking on {self.language.new_home_menu_about}')
        soup = BeautifulSoup(self.driver.page_source, "html.parser")
        menu_about = next(iter(soup.select(f"po-item-list[data-item-list*='{self.language.new_home_menu_about}']")), None)
        self.click(self.soup_to_selenium(menu_about.find_next('div')), click_type=enum.ClickType(2))
        time.sleep(1)

        self.driver.switch_to.default_content()        
        soup = self.get_current_DOM()
        labels = list(soup.select("wa-dialog .dict-tpanel .dict-tsay"))
        release_element = next(iter(filter(lambda x: x.attrs['caption'].startswith(self.language.release), labels)), None)
        database_element = next(iter(filter(lambda x: x.attrs['caption'].startswith(self.language.topdatabase), labels)), None)
        lib_element = next(iter(filter(lambda x: x.attrs['caption'].startswith(self.language.libversion), labels)), None)
        build_element = next(iter(filter(lambda x: x.attrs['caption'].startswith(self.language.build), labels)), None)

        if release_element:
            release = release_element.text.split(":")[1].strip() if release_element.text else release_element.attrs['caption'].split(":")[1].strip()
            self.log.release = release
            self.log.version = release.split(".")[0]

        if database_element:
            self.log.database = database_element.text.split(":")[1].strip() if database_element.text else database_element.attrs['caption'].split(":")[1].strip()

        if build_element:
            self.log.build_version = build_element.text.split(":")[1].strip() if build_element.text else build_element.attrs['caption'].split(":")[1].strip()

        if lib_element:
            self.log.lib_version = lib_element.text.split(":")[1].strip() if lib_element.text else lib_element.attrs['caption'].split(":")[1].strip()

        from tir.technologies.core.events import emit
        emit('webapp.set_button', button=self.language.close)

        self.wait_element(term=self.language.close, scrap_type=enum.ScrapType.MIXED,
                        optional_term='wa-button, button, .thbutton', presence=False)


    def set_log_info_tss(self):

        self.log.country = self.config.country
        self.log.execution_id = self.config.execution_id
        self.log.issue = self.config.issue

        label_element = None

        self.SetButton("Sobre")
        
        soup = self.get_current_DOM()
        endtime = time.time() + self.config.time_out
        while(time.time() < endtime and not label_element):
            soup = self.get_current_DOM()
            label_element = soup.find_all("label", string="Versão do TSS:") 
               
        if not label_element:
            raise ValueError("SetupTss fail about screen not found")
            
        labels = list(map(lambda x: x.text, soup.select("label")))
        label = labels[labels.index("Versão do TSS:")+1]
        self.log.release = next(iter(re.findall(r"[\d.]*\d+", label)), None)

        self.SetButton('x')

    def get_language(self):
        """
        [Internal]

        Gets the current language of the html.

        :return: The current language of the html.
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> language = self.get_language()
        """
        language = self.driver.find_element(By.CSS_SELECTOR, "html").get_attribute("lang")
        return language

    def search_element_position(self, field, position=1, input_field=True, direction=None, input_selector=''):
        """
        [Internal]
        Usage:
        >>> # Calling the method
        >>> self.search_element_position(field)
        """
        endtime = (time.time() + self.config.time_out)
        label = None
        elem = []
        position-=1
        regex = r"(<[^>]*>)?([\?\*\.\:]+)?"
        field = re.sub(regex, '', field).lower().strip()
        term = input_selector if input_selector else ".dict-tget, .dict-tcombobox, .dict-tmultiget"
        label_term = "label, span"
        labels_filtred = []

        if not input_field:
            term=".tsay"

        try:
            while(time.time() < endtime and not labels_filtred):
                container = self.get_current_container()
                labels = container.select(label_term)
                labels_filtred  = list(filter(lambda x: re.search(r"^{}([^a-zA-Z0-9]+)?$".format(re.escape(field)), x.text) , labels))

                if not labels_filtred:
                    labels_filtred = list(filter(lambda x: hasattr(x, "text")  and
                                  re.sub(regex, '', x.text).lower().strip().startswith(field), labels))
                    if len(labels_filtred) > 1:
                        labels_filtred = list(filter(lambda x: hasattr(x, "text") and
                                    re.sub(regex, '', x.text).lower().strip() == (field), labels))

            labels_filtered_th = list(filter(lambda x: 'th' not in self.element_name(x.parent), labels_filtred))

            labels_displayed = [x for x in labels_filtered_th if self.element_is_displayed(x)]

            if labels_displayed and len(labels_displayed) -1 >= position:
                label = labels_displayed[position]

            if not label:
                self.log_error(f"Label: '{field}'' wasn't found.")

            self.wait_until_to( expected_condition = "element_to_be_clickable", element = label, locator = By.XPATH )

            elements_candidates = self.web_scrap(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                 main_container='body', twebview=True)

            nearest_element = self.get_closest_element(label, elements_candidates,
                                                       direction, input_field, twebview=True, field=field)

            return nearest_element
            
        except AssertionError as error:
            raise error
        except Exception as error:
            logger().exception(str(error))
            self.log_error(str(error))


    def get_closest_element(self, ref_element, element_list, direction=None, input_field=True, twebview=True, field: str = ''):
        """Find the closest element by term from a reference element using euclidean distance (location x,y).

        :param ref_element: The reference element to calculate the distance from.
        :type ref_element: bs4.element.Tag
        :param direction: The direction to filter the elements. Options are 'right', 'down

        [Internal]
        Usage:
        >>> # Calling the method
        >>> self.get_closer_element_by_location(label_pos, elements_list, direction=None)
        """
        elem = []

        # Get container size
        iframe_size = self.get_iframe_size()

        # The safe values add to postion of element
        width_safe, height_safe = self.width_height(iframe_size)

        # Get location from element reference
        xy_ref_element = self.get_position_from_bs_element(ref_element)

        list_in_range = [
            x for x in element_list
            if self.element_is_displayed(x) and (
                    'readonly' not in self.soup_to_selenium(x, twebview=True).get_attribute("class") or
                    'readonly focus' in self.soup_to_selenium(x, twebview=True).get_attribute("class"))
        ]

        if not input_field:
            list_in_range = list(filter(lambda x: field.strip().lower() != x.text.strip().lower(), list_in_range))

        displayeds_in_range = list(filter(lambda x: self.element_is_displayed(x), list_in_range))

        position_list = list(map(lambda x: (x[0], self.get_position_from_bs_element(x[1])), enumerate(displayeds_in_range)))
        position_list = self.filter_by_direction(xy_ref_element, width_safe, height_safe, position_list, direction)
        distance      = self.get_distance_by_direction(xy_ref_element, position_list, direction)
        if distance:
            elem          = min(distance, key = lambda x: x[1])
            elem          = list_in_range[elem[0]]

        if not elem:
            self.log_error(f"Label '{field}' wasn't found")
        return elem


    def get_iframe_size(self):
        """
        [Internal]
        Gets the size of the current iframe when no container ID is available.

        :return: Dictionary with width and height of the iframe
        :rtype: dict
        """
        try:
            # Tenta obter o tamanho do iframe atual
            iframe_size = self.driver.execute_script("""
                var iframe = window.frameElement;
                if (iframe) {
                    return {
                        'width': iframe.offsetWidth || iframe.clientWidth,
                        'height': iframe.offsetHeight || iframe.clientHeight
                    };
                } else {
                    // Se não estiver em iframe, usa o tamanho da janela
                    return {
                        'width': window.innerWidth || document.documentElement.clientWidth,
                        'height': window.innerHeight || document.documentElement.clientHeight
                    };
                }
            """)
            return iframe_size
        except Exception:
            # Fallback para tamanho padrão se houver erro
            return None


    def width_height(self, container_size):

        if not self.range_multiplier:
            width_safe  = (container_size['width']  * 0.015)
            height_safe = (container_size['height'] * 0.01)
        elif self.range_multiplier == 1:
            width_safe  = (container_size['width']  * 0.03)
            height_safe = (container_size['height'] * 0.02)
        else:
            width_safe  = (container_size['width']  * (0.015 * self.range_multiplier))
            height_safe = (container_size['height'] * (0.01 * self.range_multiplier))

        return (width_safe, height_safe)


    def get_position_from_bs_element(self,element, twebview=True):
        """
        [Internal]

        """
        try:
            selenium_element = self.soup_to_selenium(element, twebview=twebview)
            position = selenium_element.location
            return position
        except Exception as e:
            logger().exception(str(e))

    def get_distance(self, label_pos, element_pos):
        """
        [internal]

        """
        return sqrt((pow(element_pos['x'] - label_pos['x'], 2)) + pow(element_pos['y'] - label_pos['y'],2))

    def get_element_size(self, id):
        """
        Internal
        Return Height/Width

        """
        script = f'return document.getElementById("{id}").offsetHeight;'
        height = self.driver.execute_script(script)
        script = f'return document.getElementById("{id}").offsetWidth;'
        width  = self.driver.execute_script(script)
        return {'height': height, 'width':width}

    def get_distance_x(self, x_label, x_element):
        """
        [Internal]

        """

        return (x_element['x'] - x_label['x'])

    def get_distance_y(self, y_label, y_element):
        """
        [Internal]

        """

        return (y_element['y'] - y_label['y'])


    def filter_by_direction(self, xy_label, width_safe, height_safe, position_list, direction):
        """
        [Internal]
        
        """
        if direction == False:
            return position_list

        elif direction is None:
            return list(filter(lambda xy_elem: (xy_elem[1]['y'] + height_safe >= xy_label['y'] and
                                                xy_elem[1]['x'] + width_safe >= xy_label['x']),
                               position_list))

        elif direction.lower() == 'right':
            return list(filter(
                lambda xy_elem: (xy_elem[1]['x'] > xy_label['x']) and
                                (xy_elem[1]['y'] >= xy_label['y'] - height_safe and
                                 xy_elem[1]['y'] <= xy_label['y'] + height_safe),
                position_list))

        elif direction.lower() == 'down':
            return list(filter(
                lambda xy_elem: (xy_elem[1]['y'] > xy_label['y']) and
                                (xy_elem[1]['x'] + width_safe >= xy_label['x'] and
                                 xy_elem[1]['x'] - width_safe <= xy_label['x']),
                position_list))


    def get_distance_by_direction(self, xy_label, position_list, direction):
        
        if not direction:
            get_distance = self.get_distance
        
        elif direction.lower() == 'right':
            get_distance = self.get_distance_x

        elif direction.lower() == 'down':
            get_distance = self.get_distance_y
        
        return list(map(lambda x: (x[0], get_distance(xy_label, x[1])), position_list))

    def SetValue(self, field, value, grid=False, grid_number=1, ignore_case=True, row=None, name_attr=False, position = 1, check_value=None, grid_memo_field=False, range_multiplier=None, direction=None):
        """
        Sets value of an input element.
        
        .. note::
            Attention on the grid use the field mask.
         
        :param field: The field name or label to receive the value
        :type field: str
        :param value: The value to be inputted on the element.
        :type value: str or bool
        :param grid: Boolean if this is a grid field or not. - **Default:** False
        :type grid: bool
        :param grid_number: Grid number of which grid should be inputted when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int
        :param ignore_case: Boolean if case should be ignored or not. - **Default:** True
        :type ignore_case: bool
        :param check_value: Boolean ignore input check - **Default:** True
        :type name_attr: bool
        :param row: Row number that will be filled
        :type row: int
        :param name_attr: Boolean if search by Name attribute must be forced. - **Default:** False
        :type name_attr: bool
        :param grid_memo_field: Boolean if this is a memo grid field. - **Default:** False
        :type grid_memo_field: bool
        :param range_multiplier: Integer value that refers to the distance of the label from the input object. The safe value must be between 1 to 10.
        :type range_multiplier: int
        :param direction: Desired direction to search for the element from a label, currently accepts right and down.
        :type direction: str

        Usage:

        >>> # Calling method to input value on a field:
        >>> oHelper.SetValue("A1_COD", "000001")
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field from a label text and looking an input field for a specific direction:
        >>> oHelper.SetValue("Codigo", "000001", direction='right')
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is a grid:
        >>> oHelper.SetValue("Client", "000001", grid=True)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to checkbox value on a field that is a grid:
        >>> oHelper.SetValue('Confirmado?', True, grid=True)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to checkbox value on a field that isn't a grid:
        >>> oHelper.SetValue('', True, name_attr=True, position=1)
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is on the second grid of the screen:
        >>> oHelper.SetValue("Order", "000001", grid=True, grid_number=2)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is a grid *Will not attempt to verify the entered value. Run only once.* :
        >>> oHelper.SetValue("Order", "000001", grid=True, grid_number=2, check_value = False)
        >>> oHelper.LoadGrid()
        """

        check_value = self.check_value(check_value)

        if grid_memo_field:
            self.grid_memo_field = True

        if range_multiplier:
            self.range_multiplier = range_multiplier
            
        if grid:
            self.input_grid_appender(field, value, grid_number - 1, row = row, check_value = check_value)
        elif isinstance(value, bool):
            self.click_radio(field, value, position)
        else:
            self.input_value(field, value, ignore_case, name_attr, position, check_value, direction)

    def check_value(self, check_value):

        if check_value != None:
            check_value = check_value
        elif self.config.check_value != None:
            check_value = self.config.check_value
        else:
            check_value = True

        return check_value

    def get_field(self, field, name_attr=False, position=1, input_field=True, direction=None):
        """
        [Internal]

        This method decides if field would be found by either it's name or by it's label.
        Internal method of input_value and CheckResult.

        :param field: Field name or field label to be searched
        :type field: str
        :param name_attr: Boolean if search by Name attribute must be forced. - **Default:** False
        :type name_attr: bool

        :return: Field element
        :rtype: Beautiful Soup object

        Usage:

        >>> # Calling the method:
        >>> element1 = self.get_field("A1_COD")
        >>> element2 = self.get_field("Product")
        """
        endtime = time.time() + self.config.time_out
        element =  None

        if re.match(r"\w+(_)", field) or name_attr:
            position -= 1

        while(time.time() < endtime and element is None):
            if re.match(r"\w+(_)", field) or name_attr:
                element_list = self.web_scrap(f"[name$='{field}']", scrap_type=enum.ScrapType.CSS_SELECTOR)
                if element_list and len(element_list) -1 >= position:
                    element = element_list[position]
            else:
                element = next(iter(self.web_scrap(field, scrap_type=enum.ScrapType.TEXT, label=True, input_field=input_field, direction=direction, position=position)), None)

        if element:
            element_children = next((x for x in element.contents if self.element_name(x) in ["input", "select"]), None)
            return element_children if element_children is not None else element
        else:
            self.log_error("Element wasn't found.")

    def get_web_value(self, element):
        """
        [Internal]

        Gets the current value or text of element.

        :param element: The element to get value or text from
        :type element: Selenium object

        :return: The value or text of passed element
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> current_value = self.get_web_value(selenium_field_element)
        """
        if element.tag_name == "div":
            element_children = element.find_element(By.CSS_SELECTOR, "div > * ")
            if element_children is not None:
                element = element_children

        if element.tag_name == "label":
            web_value = element.get_attribute("text")
            if not web_value:
                web_value = element.text.strip()
        elif element.tag_name == "select":
            current_select = 0 if element.get_attribute('value') == '' else int(element.get_attribute('value')) 
            selected_element = element.find_elements(By.CSS_SELECTOR, "option")[current_select]
            web_value = selected_element.text
        else:
            web_value = element.get_attribute("value")

        return web_value

    def CheckResult(self, field, user_value, po_component='po-input', position=1,
                    grid=False, line=1, grid_number=1):
        """
        Checks if a field has the value the user expects.

        :param field: The field or label of a field that must be checked.
         For a nameless column (e.g. colored status), leave it empty and select the column with ``position``
         ex: CheckResult(field="", user_value="Red", grid=True, position=1)
        :type field: str
        :param user_value: The value that the field is expected to contain.
        :type user_value: str
        :param po_component:  POUI component name that you want to check content on screen. Ignored when ``grid`` is True. - **Default:** 'po-input'
        :type po_component: str
        :param position: Which occurrence of the column to use when the grid has more than one column
         with the same label (including nameless columns), 1-based. - **Default:** 1
        :type position: int
        :param grid: Boolean if this is a grid field or not. - **Default:** False
        :type grid: bool
        :param line: Grid line that contains the column field to be checked, 1-based. - **Default:** 1
        :type line: int
        :param grid_number: Grid number of which grid should be checked when there are multiple grids on the same screen, 1-based. - **Default:** 1
        :type grid_number: int

        .. note::
            When ``grid`` is True the check is **queued**, not evaluated immediately.
            You must call :func:`LoadGrid` afterwards to run the queued grid checks.

        Usage:

        >>> # Calling method to check a value of a field:
        >>> oHelper.CheckResult("Código", "000001", 'po-input')
        >>> #-----------------------------------------
        >>> # Calling method to check a field that is on the first line of a grid:
        >>> oHelper.CheckResult("Código", "000001", grid=True, line=1)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to check a field on the second line of the second grid of the screen:
        >>> oHelper.CheckResult("Pedido", "000001", grid=True, line=2, grid_number=2)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to check the 2nd column that shares the same label:
        >>> oHelper.CheckResult("Valor", "100,00", grid=True, line=1, position=2)
        >>> oHelper.LoadGrid()

        """

        current_value = ''

        if grid:
            # Deferred/queued model (mirrors webapp_internal): grid checks are not
            # evaluated at call time. The field is queued in ``grid_check`` and the
            # actual read/compare happens when ``LoadGrid`` is called.
            self.check_grid_appender(line, field, user_value, grid_number, position)
            return
        elif po_component == 'po-input':
            po_component = "[class*='po-input']"
            input_field = self.return_input_element(field, position, term=po_component)
            input_field_element = lambda: self.soup_to_selenium(input_field, twebview=True)
            if input_field_element():
                current_value = self.get_web_value(input_field_element())

        self.log_result(field, user_value, current_value)

    def check_result_grid(self, field, line=1, grid_number=1, position=1):
        """
        [Internal]

        Reads a cell value from a POUI/Kendo grid (``po-table, kendo-grid``) using only
        POUI helpers and BeautifulSoup, mirroring the concept of ``webapp_internal.check_grid``
        (value captured via ``cell.text.strip()``) but without any dependency on webapp_internal.

        :param field: Column label to be read. Empty string targets a nameless column (e.g. colored status).
        :type field: str
        :param line: Grid line to read, 1-based. - **Default:** 1
        :type line: int
        :param grid_number: Grid index when multiple grids exist on screen, 1-based. - **Default:** 1
        :type grid_number: int
        :param position: Which occurrence of the column to use when the grid has more than one column
         with the same label (including nameless status columns), 1-based. Resolved by
         ``get_headers_from_grids``. - **Default:** 1
        :type position: int

        :return: The captured cell text. Empty string is a legitimate value.
        :rtype: str
        """
        logger().info(f"CheckResult grid: reading cell (column='{field}', line={line})")

        if line < 1 or grid_number < 1 or position < 1:
            self.log_error(f"CheckResult grid: invalid parameters "
                           f"(line={line}, grid={grid_number}, position={position}). "
                           f"'line', 'grid_number' and 'position' must be greater than or equal to 1.")

        selector = self.grid_selectors["grid_containers"]
        self.wait_element(term=selector, scrap_type=enum.ScrapType.CSS_SELECTOR)

        normalized_field = field.strip().lower() if field else ""
        endtime = time.time() + self.config.time_out
        current_value = ""
        available_columns = []
        found = False

        while time.time() < endtime and not found:
            table = self.return_table(selector=selector, table_number=grid_number)
            if not table:
                continue

            # 'column_name' + 'position' let get_headers_from_grids disambiguate duplicated
            # (or nameless) column labels, returning the correct index for the chosen occurrence.
            headers = self.get_headers_from_grids(table, column_name=field.strip(), position=position)
            if not headers or not headers[0]:
                continue
            available_columns = list(headers[0].keys())

            rows = table.select('tbody tr')
            if len(rows) < line:
                continue

            cells = rows[line - 1].select('td')
            column_index = headers[0].get(normalized_field)
            if column_index is None or column_index < 0 or column_index >= len(cells):
                continue

            try:
                current_value = cells[column_index].text.strip()
            except (StaleElementReferenceException, AttributeError):
                continue

            found = True

        if not found:
            if normalized_field and normalized_field not in available_columns:
                self.log_error(f"CheckResult grid: column '{field}' was not found in the grid. "
                               f"Available columns: {available_columns}")
            self.log_error(f"CheckResult grid: could not read the cell within the timeout "
                           f"(column='{field}', line={line}, grid={grid_number}, position={position}).")

        logger().info(f"CheckResult grid: collected value '{current_value}' "
                       f"(column='{field}', line={line}, grid={grid_number}).")
        return current_value

    def check_grid_appender(self, line, column, value=None, grid_number=1, position=1, ignore_case=True):
        """
        [Internal]

        Adds a value to the check queue of a grid, to be consumed later by ``LoadGrid``.

        Mirrors the concept of ``webapp_internal.check_grid_appender``. Note that, unlike
        the webapp (which stores 0-based indices), the POUI queue keeps ``line``,
        ``grid_number`` and ``position`` as 1-based values, because they are handed
        straight to ``check_result_grid``, which already works with 1-based indices.

        :param line: The grid line to be checked, 1-based.
        :type line: int
        :param column: The column label to be checked.
        :type column: str
        :param value: The value that is expected.
        :type value: str
        :param grid_number: Which grid to use when multiple grids exist on the screen, 1-based. - **Default:** 1
        :type grid_number: int
        :param position: Occurrence of the column to use when the label repeats, 1-based. - **Default:** 1
        :type position: int
        :param ignore_case: Whether the comparison should ignore case. - **Default:** True
        :type ignore_case: bool

        Usage:

        >>> # Calling the method:
        >>> self.check_grid_appender(1, "Código", "000001", 1)
        """
        self.grid_check.append([line, column, value, grid_number, position, ignore_case])

    def create_x3_tuple(self):
        """
        [Internal]

        Extension point for SX3 metadata loading in POUI.

        Mirrors the concept of ``webapp_internal.create_x3_tuple``: it collects the field
        codes currently queued for input/check and would return the x3 dictionaries
        (field -> type / size / title). SX3 loading is **not** performed in POUI yet, so
        this currently returns an empty tuple. Keeping the call inside ``LoadGrid`` lets
        the grid flow evolve to use field metadata (masks, types, titles) without changing
        its callers.

        :return: A tuple of x3 dictionaries. Empty while SX3 loading is not implemented.
        :rtype: tuple
        """
        inputs = list(map(lambda x: x[0], self.grid_input))
        checks = list(map(lambda x: x[1], self.grid_check))
        fields = list(filter(lambda x: x and "_" in x, inputs + checks))

        # TODO: load SX3 metadata for `fields` (e.g. from core/data/sx3.csv) and return
        # (field_to_type, field_to_size, field_to_title), as webapp_internal does.
        x3_dictionaries = ()

        if fields:
            logger().debug(f"LoadGrid: {len(fields)} field(s) look like x3 codes; "
                           f"SX3 metadata loading is not implemented in POUI yet.")

        return x3_dictionaries

    def LoadGrid(self):
        """
        Runs all queued grid actions (input and check) and empties the queues afterwards.

        Must be called after ``SetValue`` and ``CheckResult`` calls that set ``grid=True``.
        This mirrors the webapp flow so scripts keep the same shape across technologies.

        Usage:

        >>> # After CheckResult:
        >>> oHelper.CheckResult("Código", "000001", grid=True, line=1)
        >>> oHelper.LoadGrid()
        """
        # SX3 metadata foundation (currently a no-op in POUI, see create_x3_tuple).
        self.create_x3_tuple()

        for field in self.grid_check:
            line, column, value, grid_number, position, ignore_case = field
            logger().info(f"Checking grid field value: {column}")
            current_value = self.check_result_grid(column, line, grid_number, position)
            self.log_result(column, value, current_value)

        self.clear_grid()

    def clear_grid(self):
        """
        [Internal]

        Empties the grid input and check queues.

        Usage:

        >>> # Calling the method:
        >>> self.clear_grid()
        """
        self.grid_input = []
        self.grid_check = []

    def log_result(self, field, user_value, captured_value):
        """
        [Internal]

        Logs the result of comparison between user value and captured value.

        :param field: The field whose values would be compared
        :type field: str
        :param user_value: The value the user expects
        :type user_value: str
        :param captured_value: The value that was captured on the screen
        :type captured_value: str

        Usage:

        >>> # Calling the method:
        >>> self.log_result("A1_COD", "000001", "000001")
        """
        txtaux = ""
        message = ""

        if user_value != captured_value:
            message = self.create_message([txtaux, field, user_value, captured_value], enum.MessageType.INCORRECT)

        self.compare_field_values(field, user_value, captured_value, message)

    def GetValue(self, field, grid=False, line=1, grid_number=1, grid_memo_field=False):
        """
        Gets the current value or text of element.

        :param field: The field or label of a field that must be checked.
        :type field: str
        :param grid: Boolean if this is a grid field or not. - **Default:** False
        :type grid: bool
        :param line: Grid line that contains the column field to be checked.- **Default:** 1
        :type line: int
        :param grid_number: Grid number of which grid should be checked when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int
        :param grid_memo_field: Boolean if this is a memo grid field. - **Default:** False
        :type grid_memo_field: bool

        Usage:

        >>> # Calling the method:
        >>> current_value = oHelper.GetValue("A1_COD")
        """
        endtime = time.time() + self.config.time_out
        element = None

        if grid_memo_field:
            self.grid_memo_field = True

        if not grid:
            while ( (time.time() < endtime) and (not element) and (not hasattr(element, "name")) and (not hasattr(element, "parent"))):           
                element = self.get_field(field)
                if ( hasattr(element, "name") and hasattr(element, "parent") ):
                    selenium_element = lambda: self.driver.find_element(By.XPATH, xpath_soup(element))
                    value = self.get_web_value(selenium_element())
        else:
            field_array = [line-1, field, "", grid_number-1]
            x3_dictionaries = self.create_x3_tuple()
            value = self.check_grid(field_array, x3_dictionaries, get_value=True)

        if ( not value ):
            self.log_error("GetValue element is none")
       
        return value


    def restart(self):
        """
        [Internal]

        Restarts the Protheus Webapp and fills the initial screens.

        Usage:

        >>> # Calling the method:
        >>> self.restart()
        """
        webdriver_exception = None

        try:
            if self.restart_counter == 2:
                logger().info("Closing the Browser")
                self.driver.close()
                logger().info("Starting the Browser")
                self.Start()
            else:
                logger().info("Refreshing the Browser")
                self.driver_refresh()
        except WebDriverException as e:
            webdriver_exception = e

        if webdriver_exception:
            message = f"Wasn't possible execute Start() method: {next(iter(webdriver_exception.msg.split(':')), None)}"
            self.assertTrue(False, message)
        
        if self.config.coverage and self.config.initial_program != ''  and self.restart_counter < 3:
            self.open_url_coverage(url=self.config.url, initial_program=self.config.initial_program, environment=self.config.environment)

        try:
            self.driver.switch_to_alert().accept()
        except:
            pass

        if self.config.initial_program != ''  and self.restart_counter < 3:

            if not self.config.skip_environment and not self.config.coverage:
                self.program_screen(self.config.initial_program)
            self.user_screen()
            self.environment_screen()

            endtime = time.time() + self.config.time_out
            while(time.time() < endtime and not self.element_exists(term=".tmenu", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")):
                self.close_warning_screen()
                self.close_modal()

            
            if self.config.routine:
                if self.config.routine_type.lower() == 'setlateralmenu':
                    self.SetLateralMenu(self.config.routine)
                elif self.config.routine_type.lower() == 'program':
                    self.set_program(self.config.routine, self.config.routine_module)

    def driver_refresh(self):
        """
        [Internal]

        Refresh the driver.

        Usage:

        >>> # Calling the method:
        >>> self.driver_refresh()
        """
        if self.config.smart_test or self.config.debug_log:
            logger().info("Driver Refresh")

        self.driver.refresh()
        ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.F5).key_up(Keys.CONTROL).perform()

    def Finish(self):
        """
        Exit the protheus Webapp.

        Usage:

        >>> # Calling the method.
        >>> oHelper.Finish()
        """

        if self.config.new_home:
            self.finish_new_home()
            return
        
        element = None
        text_cover = None
        string = "Aguarde... Coletando informacoes de cobertura de codigo."
        timeout = 900
        click_counter = 1
        
        if self.config.coverage:
            endtime = time.time() + timeout

            while((time.time() < endtime) and (not element or not text_cover)):

                ActionChains(self.driver).key_down(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down('q').perform()
                ActionChains(self.driver).key_up(Keys.CONTROL).perform()

                element = self.wait_element_timeout(term=self.language.finish, scrap_type=enum.ScrapType.MIXED,
                 optional_term=".tsay", timeout=5, step=1, main_container="body", check_error = False)

                if element:
                    if self.click_button_finish(click_counter):                        
                        self.WaitShow(string)
                        text_cover = self.search_text(selector=".tsay", text=string)
                        if text_cover:
                            logger().info(string)
                            timeout = endtime - time.time()
                            if timeout > 0:
                                self.wait_element_timeout(term=string, scrap_type=enum.ScrapType.MIXED,
                                optional_term=".tsay", timeout=timeout, step=0.1, main_container="body", check_error = False)
                    click_counter += 1
                    if click_counter > 3:
                        click_counter = 1
        else:
            endtime = time.time() + self.config.time_out
            while( time.time() < endtime and not element ):

                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys('q').key_up(Keys.CONTROL).perform()
                soup = self.get_current_DOM()
                element = soup.find_all(text=self.language.finish)

                self.wait_element_timeout(term=self.language.finish, scrap_type=enum.ScrapType.MIXED, optional_term=".tsay", timeout=5, step=0.5, main_container="body")

            if not element:
                logger().warning("Warning method finish use driver.refresh. element not found")

            self.driver_refresh() if not element else self.SetButton(self.language.finish)

    def finish_new_home(self):
        logger().info('Finishing on the new home.')

        user_icon = None
        exit_button = None
        finish_button = None
        endtime = time.time() + self.config.time_out
        get_soup = lambda: BeautifulSoup(self.driver.page_source, "html.parser")

        self.switch_to_header_iframe()
        time.sleep(0.5)

        logger().debug('Clicking on user icon.')
        while((time.time() < endtime) and not user_icon):
            soup = get_soup()
            user_icon = next(iter(soup.select('li.po-header-nav-customer-container')), None)
        if not user_icon:
            self.log_error("Couldn't find element user_icon")
        self.click(self.soup_to_selenium(user_icon), click_type=enum.ClickType(2))
        time.sleep(0.5)

        logger().debug('Clicking on exit button.')
        while((time.time() < endtime) and not exit_button):
            soup = get_soup()
            exit_button = next(iter(soup.select(f'po-item-list[data-item-list*="{self.language.exit}"] span')), None)
        if not exit_button:
            self.log_error("Couldn't find element exit_button")
        self.click(self.soup_to_selenium(exit_button), click_type=enum.ClickType(2))
        time.sleep(0.5)

        logger().debug('Clicking on finish button.')
        while((time.time() < endtime) and not finish_button):
            soup = get_soup()
            finish_button = next(iter(soup.select(f"po-button[p-label='{self.language.finish}']")), None)

            if not finish_button:
                buttons = soup.select(f"po-button")
                finish_button = next(iter(list(filter(lambda x: x.text == self.language.finish, buttons))), None)
        
        if not finish_button:
            self.log_error("Couldn't find element finish_button")
        self.click(self.soup_to_selenium(finish_button), click_type=enum.ClickType(2))
        time.sleep(0.5)

        self.driver.switch_to.default_content()

    def switch_to_header_iframe(self):

        success = False

        endtime = time.time() + self.config.time_out
        while((time.time() < endtime) and not success):

            self.driver.switch_to.default_content()
            iframes = self.driver.find_elements(By.CSS_SELECTOR, '[class*="twebview"], [class*="dict-twebengine"]')
            iframes = list(filter(lambda x: x.is_displayed(), iframes))            

            for iframe in iframes:
                self.driver.switch_to.frame(self.find_shadow_element('iframe', iframe)[0])
                soup = BeautifulSoup(self.driver.page_source, "html.parser")
                if soup.select('.po-header-nav'):
                    success = True
                    break

                self.driver.switch_to.default_content()


    def click_button_finish(self, click_counter=None):
        """
        [internal]

        This method is reponsible to click on button finish

        """
        button = None
        listButtons = []
        try:
            soup = self.get_current_DOM()
            listButtons = soup.select('button')
            button = next(iter(list(filter(lambda x: x.text == self.language.finish ,listButtons ))), None)
            if button:
                button_element = lambda : self.soup_to_selenium(button)            
                self.scroll_to_element(button_element())
                self.set_element_focus(button_element())
                if self.click(button_element(), click_type=enum.ClickType(click_counter)):
                    return True
                else:
                    return False
        except Exception as e:
            logger().exception(f"Warning Finish method exception - {str(e)}")
            return False

    def LogOff(self):
        """
        Logs out of the Protheus Webapp.

        Usage:

        >>> # Calling the method.
        >>> oHelper.LogOff()
        """
        element = None
        text_cover = None
        string = "Aguarde... Coletando informacoes de cobertura de codigo."
        timeout = 900
        click_counter = 1
        
        if self.config.coverage:
            endtime = time.time() + timeout

            while((time.time() < endtime) and (not element or not text_cover)):

                ActionChains(self.driver).key_down(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down('q').perform()
                ActionChains(self.driver).key_up(Keys.CONTROL).perform()

                element = self.wait_element_timeout(term=self.language.logOff, scrap_type=enum.ScrapType.MIXED,
                 optional_term=".tsay", timeout=5, step=1, main_container="body", check_error = False)

                if element:
                    if self.click_button_logoff(click_counter):                        
                        text_cover = self.search_text(selector=".tsay", text=string)
                        if text_cover:
                            logger().info(string)
                            timeout = endtime - time.time()
                            if timeout > 0:
                                self.wait_element_timeout(term=string, scrap_type=enum.ScrapType.MIXED,
                                optional_term=".tsay", timeout=timeout, step=0.1, main_container="body", check_error = False)
                    click_counter += 1
                    if click_counter > 3:
                        click_counter = 1
        else:
            endtime = time.time() + self.config.time_out
            while( time.time() < endtime and not element ):

                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys('q').key_up(Keys.CONTROL).perform()
                soup = self.get_current_DOM()
                element = soup.find_all(text=self.language.logOff)

                self.wait_element_timeout(term=self.language.logOff, scrap_type=enum.ScrapType.MIXED, optional_term=".tsay", timeout=5, step=0.5, main_container="body")

            if not element:
                logger().warning("Warning method finish use driver.refresh. element not found")

            self.driver_refresh() if not element else self.SetButton(self.language.logOff)

    def click_button_logoff(self, click_counter=None):
        """
        [internal]

        This method is reponsible to click on button finish

        """
        button = None
        listButtons = []
        try:
            soup = self.get_current_DOM()
            listButtons = soup.select('button')
            button = next(iter(list(filter(lambda x: x.text == self.language.logOff ,listButtons ))), None)
            if button:
                button_element = lambda : self.soup_to_selenium(button)            
                self.scroll_to_element(button_element())
                self.set_element_focus(button_element())
                if self.click(button_element(), click_type=enum.ClickType(click_counter)):
                    return True
                else:
                    return False
        except Exception as e:
            logger().exception(f"Warning Finish method exception - {str(e)}")
            return False


    def web_scrap(self, term, scrap_type=enum.ScrapType.TEXT, optional_term=None, label=False, main_container=None,
                  check_error=True, check_help=True, input_field=True, direction=None,
                  position=1, twebview=None):
        """
        [Internal]

        Returns a BeautifulSoup object list based on the search parameters.

        Does not support ScrapType.XPATH as scrap_type parameter value.

        :param term: The first search term. A text or a selector
        :type term: str
        :param scrap_type: The type of webscraping. - **Default:** enum.ScrapType.TEXT
        :type scrap_type: enum.ScrapType.
        :param optional_term: The second search term. A selector used in MIXED webscraping. - **Default:** None
        :type optional_term: str
        :param label: If the search is based on a label near the element. - **Default:** False
        :type label: bool
        :param main_container: The selector of a container element that has all other elements. - **Default:** None
        :type main_container: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        :return: List of BeautifulSoup4 elements based on search parameters.
        :rtype: List of BeautifulSoup4 objects

        Usage:

        >>> #All buttons
        >>> buttons = self.web_scrap(term="button", scrap_type=enum.ScrapType.CSS_SELECTOR)
        >>> #----------------#
        >>> #Elements that contain the text "Example"
        >>> example_elements = self.web_scrap(term="Example")
        >>> #----------------#
        >>> #Elements with class "my_class" and text "my_text"
        >>> elements = self.web_scrap(term="my_text", scrap_type=ScrapType.MIXED, optional_term=".my_class")
        """

        if twebview == None:
            twebview = True if not self.config.poui else False

        try:
            endtime = time.time() + self.config.time_out
            container =  None
            while(time.time() < endtime and container is None):
                soup = self.get_current_DOM(twebview)

                if check_error:
                    self.search_for_errors(check_help)

                if self.config.log_file:
                    with open(f"{term + str(scrap_type) + str(optional_term) + str(label) + str(main_container) + str(random.randint(1, 101)) }.txt", "w") as text_file:
                        text_file.write(f" HTML CONTENT: {str(soup)}")

                container_selector = self.base_container
                if (main_container is not None):
                    container_selector = main_container

                containers = self.zindex_sort(soup.select(container_selector), reverse=True)

                if self.base_container in container_selector:
                    container = self.containers_filter(containers)

                container = next(iter(containers), None) if isinstance(containers, list) else container

            if container is None:
                raise Exception(f"Web Scrap couldn't find container - term: {term}")

            if (scrap_type == enum.ScrapType.TEXT):
                if label:
                    return self.find_label_element(term, container, input_field=input_field, direction=direction, position=position)
                elif not re.match(r"\w+(_)", term):
                    element = self.filter_label_element(term, container, optional_term, position=position, twebview=twebview)
                    return element if element else []
                else:
                    return list(filter(lambda x: term.lower() in x.text.lower(), container.select("div > *")))
            elif (scrap_type == enum.ScrapType.CSS_SELECTOR):
                return list(filter(lambda x: self.element_is_displayed(x, twebview=twebview), container.select(term)))
            elif (scrap_type == enum.ScrapType.MIXED and optional_term is not None):
                if not twebview:
                    return self.filter_label_element(term, container, twebview=twebview, label_selector=optional_term, position=position)
                else:
                    return list(filter(lambda x: term.lower() in x.text.lower(), container.select(optional_term)))
            elif (scrap_type == enum.ScrapType.SCRIPT):
                script_result = self.driver.execute_script(term)
                return script_result if isinstance(script_result, list) else []
            else:
                return []
        except AssertionError:
            raise
        except Exception as e:
            self.log_error(str(e))

    def search_for_errors(self, check_help=True):
        """
        [Internal]
        Searches for errors and alerts in the screen.
        Usage:
        >>> # Calling the method:
        >>> self.search_for_errors()
        """
        endtime = time.time() + self.config.time_out
        soup = None
        top_layer = None

        while(time.time() < endtime and not soup):
            soup = self.get_current_DOM()

        try:   
            if not soup:
                self.log_error("Search for erros couldn't find DOM")
            message = ""
            top_layer = next(iter(self.zindex_sort(soup.select(".tmodaldialog, .ui-dialog"), True)), None)

        except AttributeError as e:
            self.log_error(f"Search for erros couldn't find DOM\n Exception: {str(e)}")

        if not top_layer:
            return None

        icon_alert = next(iter(top_layer.select("img[src*='fwskin_info_ico.png']")), None)
        icon_error_log = next(iter(top_layer.select("img[src*='openclosing.png']")), None)
        if (not icon_alert or not check_help) and not icon_error_log:
            return None

        if icon_alert:
            label = reduce(lambda x,y: f"{x} {y}", map(lambda x: x.text.strip(), top_layer.select(".tsay label")))
            if self.language.messages.error_msg_required in label:
                message = self.language.messages.error_msg_required
            elif "help:" in label.lower() and self.language.problem in label:
                message = label
            else:
                return None

        elif icon_error_log:
            label = reduce(lambda x,y: f"{x} {y}", map(lambda x: x.text.strip(), top_layer.select(".tsay label")))
            textarea = next(iter(top_layer.select("textarea")), None)
            textarea_value = self.driver.execute_script(f"return arguments[0].value", self.driver.find_element(By.XPATH, xpath_soup(textarea)))

            error_paragraphs = textarea_value.split("\n\n")
            error_message = f"Error Log: {error_paragraphs[0]} - {error_paragraphs[1]}" if len(error_paragraphs) > 2 else label
            message = error_message.replace("\n", " ")

            button = next(iter(filter(lambda x: self.language.details.lower() in x.text.lower(),top_layer.select("button"))), None)
            self.click(self.driver.find_element(By.XPATH, xpath_soup(button)))
            time.sleep(1)
        self.restart_counter += 1
        self.log_error(message)

    def create_message(self, args, message_type=enum.MessageType.CORRECT):
        """
        [Internal]

        Returns default messages used all throughout the class based on input parameters.

        Each message type has a different number of placeholders to be passed as a list through args parameter:

        Correct Message = *"{} Value of field {} is correct!"* - **2 placeholders**

        Incorrect Message = *"{} Value expected for field \"{}\" ({}) is not equal to what was found ({})."* - **3 placeholders**

        Disabled Message = *"{} Field \"{}\" is disabled."* - **2 placeholders**

        AssertError Message = *"Failed: Value expected for field {}: \"{}\" is different from what was found \"{}\"."* - **2 placeholders**

        :param args: A list of strings to be replaced in each message.
        :type args: List of str
        :param message_type: Enum of which message type should be created. - **Default:** enum.MessageType.Correct
        :type message_type: enum.MessageType

        Usage:

        >>> # Calling the method:
        >>> message = self.create_message([txtaux, field, user_value, captured_value], enum.MessageType.INCORRECT)
        """
        correctMessage = "{} Value of field {} is correct!"
        incorrectMessage = "{} Value expected for field \"{}\" ({}) is not equal to what was found ({})."
        disabledMessage = "{} Field \"{}\" is disabled."
        assertErrorMessage = "Failed: Value expected for field {}: \"{}\" is different from what was found \"{}\"."

        if message_type == enum.MessageType.INCORRECT:
            return incorrectMessage.format(args[0], args[1], args[2], args[3])
        elif message_type == enum.MessageType.DISABLED:
            return disabledMessage.format(args[0], args[1])
        elif message_type == enum.MessageType.ASSERTERROR:
            return assertErrorMessage.format(args[0], args[1], args[2])
        else:
            return correctMessage.format(args[0], args[1])


    def element_exists(self, term, scrap_type=enum.ScrapType.TEXT, position=0, optional_term="",
                       main_container=".body", check_error=True, twebview=True, use_current_container=False):
        """
        [Internal]

        Returns a boolean if element exists on the screen.

        :param term: The first term to use on a search of element
        :type term: str
        :param scrap_type: Type of element search. - **Default:** enum.ScrapType.TEXT
        :type scrap_type: enum.ScrapType
        :param position: Position which element is located. - **Default:** 0
        :type position: int
        :param optional_term: Second term to use on a search of element. Used in MIXED search. - **Default:** "" (empty string)
        :type optional_term: str
        :param main_container: CSS selector of the main container to search within. - **Default:** ".body"
        :type main_container: str
        :param check_error: Whether to search for and report errors on the screen. - **Default:** True
        :type check_error: bool
        :param twebview: Whether to switch to iframe/twebview context before searching. - **Default:** True
        :type twebview: bool
        :param use_current_container: If True, uses get_current_container() instead of get_current_DOM(). - **Default:** False
        :type use_current_container: bool

        :return: True if element is present. False if element is not present. Returns None if unexpected error occurs during web scraping.
        :rtype: bool or None

        Usage:

        >>> element_is_present = element_exists(term=".ui-dialog", scrap_type=enum.ScrapType.CSS_SELECTOR)
        >>> element_is_present = element_exists(term=".tmodaldialog.twidget", scrap_type=enum.ScrapType.CSS_SELECTOR, position=initial_layer+1)
        >>> element_is_present = element_exists(term=text, scrap_type=enum.ScrapType.MIXED, optional_term=".tsay")
        """

        element_list = []
        containers = None

        if scrap_type == enum.ScrapType.SCRIPT:
            return bool(self.driver.execute_script(term))
        elif (scrap_type != enum.ScrapType.MIXED and not (scrap_type == enum.ScrapType.TEXT and not re.match(r"\w+(_)", term))):
            selector = term
            if scrap_type == enum.ScrapType.CSS_SELECTOR:
                by = By.CSS_SELECTOR
            elif scrap_type == enum.ScrapType.XPATH:
                by = By.XPATH
            elif scrap_type == enum.ScrapType.TEXT:
                by = By.CSS_SELECTOR
                selector = f"[name*='{term}']"

            if scrap_type != enum.ScrapType.XPATH:
                soup = self.get_current_container() if use_current_container else self.get_current_DOM(twebview)

                if not soup:
                    return False

                if check_error:
                    self.search_for_errors()

                container_selector = self.base_container
                if (main_container is not None):
                    container_selector = main_container

                try:
                    containers_soup = soup.select(container_selector)

                    if not containers_soup:
                        return False

                    containers = self.zindex_sort(containers_soup, reverse=True)

                except Exception as e:
                    logger().exception(f"Warning element_exists containers exception:\n {str(e)}")
                    pass

                if self.base_container in container_selector:
                    container = self.containers_filter(containers)

                container = next(iter(containers), None) if isinstance(containers, list) else containers

                if not container:
                    return False

                try:
                    container_element = self.driver.find_element(By.XPATH, xpath_soup(container))
                except Exception as e:
                    logger().debug(f"Container element not found: {str(e)}")
                    return False
            else:
                container_element = self.driver
            try:
                if twebview:
                    self.switch_to_iframe()
                    element_list = list(filter(lambda x: x.is_displayed(), self.driver.find_elements(By.CSS_SELECTOR, selector)))
                else:
                    element_list = list(filter(lambda x: x.is_displayed(), container_element.find_elements(by, selector)))
            except Exception as e:
                logger().debug(f"Error finding elements: {str(e)}")
                return None
        else:
            if scrap_type == enum.ScrapType.MIXED:
                selector = optional_term
            else:
                selector = "div"

        if not element_list:
            element_list = self.web_scrap(term=term, scrap_type=scrap_type, optional_term=optional_term, main_container=main_container, check_error=check_error, twebview=twebview, position=position)
            if not element_list:
                return None

        if position == 0:
            return len(element_list) > 0
        else:
            return len(element_list) >= position

    def children_element_count(self, element_selector, children_selector):
        """
        [Internal]

        Returns the count of elements of a certain CSS Selector that exists within a certain element located also via CSS Selector.

        :param element_selector: The selector to find the first element.
        :type element_selector: str
        :param children_selector: The selector to find the children elements inside of the first element.
        :type children_selector: str

        :return: The count of elements matching the children_selector inside of element_selector.
        :rtype: int

        Usage:

        >>> # Calling the method:
        >>> self.children_element_count(".tmenu", ".tmenuitem")
        """
        script = f"return document.querySelector('{element_selector}').querySelectorAll('{children_selector}').length;"
        return int(self.driver.execute_script(script))

    def WaitHide(self, string, timeout=None, throw_error = True):
        """
        Search string that was sent and wait hide the element.

        :param string: String that will hold the wait.
        :type string: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitHide("Processing")
        """
        logger().info("Waiting processing...")

        if not timeout:
            timeout = 1200
        
        endtime = time.time() + timeout
        while(time.time() < endtime):

            element = None
            
            element = self.web_scrap(term=string, scrap_type=enum.ScrapType.MIXED, optional_term="po-loading-overlay", main_container = self.containers_selectors["AllContainers"], check_help=False)
            element = next(iter(element), None)
            if hasattr(element, "attrs") and "hidden" in element.attrs:
                element = []

            if not element:
                return
            if endtime - time.time() < 1180:
                time.sleep(0.5)

        if not throw_error:
            return False
        else:
            self.log_error(f"Element {string} not found")

    def WaitShow(self, string, timeout=None, throw_error = True):
        """
        Search string that was sent and wait show the elements.

        :param string: String that will hold the wait.
        :type string: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitShow("Processing")
        """
        logger().info(f"Waiting show text '{string}'...")

        if not timeout:
            timeout = 1200

        endtime = time.time() + timeout
        while(time.time() < endtime):

            element = None

            element = self.web_scrap(term=string, scrap_type=enum.ScrapType.MIXED, optional_term="po-loading-overlay, span, .po-modal-title, .po-page-header-title, .thf-empty-state-title, .grid-no-data-container h2", main_container = self.containers_selectors["AllContainers"], check_help=False)

            if element:
                return element

            if endtime - time.time() < 1180:
                time.sleep(0.5)

        if not throw_error:
            return False
        else:
            self.log_error(f"Element {string} not found")

    def WaitProcessing(self, itens, timeout=None):
        """
        Uses WaitShow and WaitHide to Wait a Processing screen

        :param itens: List of itens that will hold the wait.
        :type itens: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitProcessing("Processing")
        """
        if not timeout:
            timeout = 1200

        self.WaitShow(itens, timeout, throw_error = False)

        self.WaitHide(itens, timeout, throw_error = False)

    def wait_element_is_blocked(self, parent_id):
        """

        :param parent_id:
        :return:
        """

        logger().debug("Wait for element to be blocked...")

        element = False

        endtime = time.time() + 10

        while(time.time() < endtime and not element):

            tpanels = self.get_current_container().select(".tpanel")

            if tpanels:

                tpanels_filtered = list(filter(lambda x: self.element_is_displayed(x), tpanels))

                element = next(iter(list(filter(lambda x: x.attrs["id"] == parent_id, tpanels_filtered))), None)

        if element:
            return  "readonly" in element.get_attribute_list("class") or "hidden"  in element.get_attribute_list("class")
        else:
            return False
    
    def wait_element_is_not_displayed(self, element_soup, timeout = 5 , step=0.3):
        """
        [Internal]

        Wait element.is_displayed() return false
        :param element_soup: The element soup.
        :type element_soup: BeautifulSoup object.
        :param timeout: The maximum amount of time of wait. - **Default:** 5.0
        :type timeout: float
        :param step: The amount of time each step should wait. - **Default:** 0.1
        :type step: float

        Usage:

        >>> # Calling the method:
        >>> self.wait_element_is_not_displayed(soup_element, 10, 0.5)
        """
        endtime = time.time() + timeout
        try:
            logger().debug('Waiting for element to disappear')
            while(self.element_is_displayed(element_soup) and time.time() <= endtime):
                time.sleep(step)
        except Exception:
            return

    def wait_element_is_focused(self, element_selenium = None, time_out = 5, step = 0.1):
        """
        [ Internal ]
        Wait element Lose focus
        """
        endtime = time.time() + time_out
        while( element_selenium and time.time() < endtime and self.switch_to_active_element() != element_selenium() ):
            time.sleep(step)

    def wait_element_is_not_focused(self, element_selenium = None, time_out = 5, step = 0.1):
        """
        [ Internal ]
        Wait element Lose focus
        """
        endtime = time.time() + time_out
        while( element_selenium and time.time() < endtime and self.switch_to_active_element() == element_selenium() ):
            time.sleep(step)

    def switch_to_active_element(self):
        """
        [Internal]
        Call switch_to_active_element method
        """
        try:
            return self.driver.switch_to.active_element
        except NoSuchElementException:
            return None
        except Exception as e:
            logger().debug(f"Warning switch_to.active_element exception : {str(e)}")
            return None

    def wait_element(self, term, scrap_type=enum.ScrapType.CSS_SELECTOR, presence=True, position=0, optional_term=None, main_container="body", check_error=True, twebview=True):
        """
        [Internal]

        Waits until the desired element is located on the screen.

        :param term: The first search term. A text or a selector.
        :type term: str
        :param scrap_type: The type of webscraping. - **Default:** enum.ScrapType.TEXT
        :type scrap_type: enum.ScrapType.
        :param presence: If the element should exist or not in the screen. - **Default:** False
        :type presence: bool
        :param position: If the element should exist at a specific position. e.g. The fourth button. - **Default:** 0
        :type position: int
        :param optional_term: The second search term. A selector used in MIXED webscraping. - **Default:** None
        :type optional_term: str
        :param main_container: The selector of a container element that has all other elements. - **Default:** None
        :type main_container: str

        Usage:

        >>> # Calling the method:
        >>> self.wait_element(term=".ui-button.ui-dialog-titlebar-close[title='Close']", scrap_type=enum.ScrapType.CSS_SELECTOR)
        """

        twebview = True if not self.config.poui else False

        endtime = time.time() + self.config.time_out
        if self.config.debug_log:
            logger().debug("Waiting for element")

        if presence:
            while (not self.element_exists(term, scrap_type, position, optional_term, main_container, check_error,
                                           twebview) and time.time() < endtime):
                time.sleep(0.1)
        else:
            while (self.element_exists(term, scrap_type, position, optional_term, main_container, check_error,
                                       twebview) and time.time() < endtime):
                time.sleep(0.1)

        if time.time() > endtime:
            if term == "[name='cGetUser']":
                self.close_resolution_screen()
            else:
                if ".ui-button.ui-dialog-titlebar-close[title='Close']" in term:
                    return False
                self.restart_counter += 1
                if presence:
                    self.log_error(f"Element '{term}' not found!")
                else:
                    self.log_error(f"Element '{term}' remained on screen until timeout (expected it to disappear)!")

        presence_endtime = time.time() + 10
        if presence:

            if self.config.debug_log:
                logger().debug("Element found! Waiting for element to be displayed.")

            element = next(iter(self.web_scrap(term=term, scrap_type=scrap_type, optional_term=optional_term, main_container=main_container, check_error=check_error, twebview=twebview)), None)

            if element is not None:

                if twebview:
                    self.switch_to_iframe()

                sel_element = lambda:self.soup_to_selenium(element)
                sel_element_isdisplayed = False

                while(not sel_element_isdisplayed and time.time() < presence_endtime):
                    try:
                        if sel_element != None:
                            sel_element_isdisplayed = sel_element().is_displayed()
                        else:
                            sel_element = lambda:self.soup_to_selenium(element)
                        time.sleep(0.1)
                    except AttributeError:
                        pass
                    except StaleElementReferenceException:
                        pass


    def wait_element_timeout(self, term, scrap_type=enum.ScrapType.TEXT, timeout=5.0, step=0.1, presence=True,
                             position=0, optional_term=None, main_container=".tmodaldialog,.ui-dialog, body",
                             check_error=True, twebview=False, use_current_container=False):
        """
        [Internal]

        Waits until the desired element is located on the screen or until the timeout is met.

        :param term: The first search term. A text or a selector.
        :type term: str
        :param scrap_type: The type of webscraping. - **Default:** enum.ScrapType.TEXT
        :type scrap_type: enum.ScrapType.
        :param timeout: The maximum amount of time of wait. - **Default:** 5.0
        :type timeout: float
        :param timeout: The amount of time each step should wait. - **Default:** 0.1
        :type timeout: float
        :param presence: If the element should exist or not in the screen. - **Default:** False
        :type presence: bool
        :param position: If the element should exist at a specific position. e.g. The fourth button. - **Default:** 0
        :type position: int
        :param optional_term: The second search term. A selector used in MIXED webscraping. - **Default:** None
        :type optional_term: str
        :param main_container: The selector of a container element that has all other elements. - **Default:** None
        :type main_container: str

        Usage:

        >>> # Calling the method:
        >>> self.wait_element_timeout(term=button, scrap_type=enum.ScrapType.MIXED, optional_term="button", timeout=10, step=0.1)
        """
        success = False
        if presence:
            endtime = time.time() + timeout
            while time.time() < endtime:
                time.sleep(step)
                if self.element_exists(term, scrap_type, position, optional_term, main_container, check_error,
                                       twebview, use_current_container):
                    success = True
                    break
        else:
            endtime = time.time() + timeout
            while time.time() < endtime:
                time.sleep(step)
                if not self.element_exists(term, scrap_type, position, optional_term, main_container, check_error,
                                           twebview, use_current_container):
                    success = True
                    break

        if presence and success:
            if self.config.debug_log:
                logger().debug("Element found! Waiting for element to be displayed.")
            element = next(iter(self.web_scrap(term=term, scrap_type=scrap_type, optional_term=optional_term, main_container=main_container, check_error=check_error, twebview=twebview)), None)
            if element is not None:
                sel_element = lambda: self.driver.find_element(By.XPATH, xpath_soup(element))
                endtime = time.time() + timeout
                while(time.time() < endtime and not self.element_is_displayed(element)):
                    try:
                        time.sleep(0.1)
                        self.scroll_to_element(sel_element())
                        if(sel_element().is_displayed()):
                            break
                    except:
                        continue
        return success

    def get_selected_row(self, rows):
        """
        [Internal]

        From a list of rows, filter the selected one.

        :param rows: List of rows.
        :type rows: List of Beautiful Soup objects

        :return: The selected row.
        :rtype: Beautiful Soup object.

        Usage:

        >>> # Calling the method:
        >>> selected_row = self.get_selected_row(rows)
        """
        filtered_rows = list(filter(lambda x: len(x.select("td.selected-cell")), rows))
        if filtered_rows:
            return next(iter(filtered_rows))
        else:
            filtered_rows = list(filter(lambda x: "selected-row" == self.soup_to_selenium(x).get_attribute('class'), rows))
            if filtered_rows:
                return next(iter(list(filter(lambda x: "selected-row" == self.soup_to_selenium(x).get_attribute('class'), rows))), None)


    def try_send_keys(self, element_function, key, try_counter=1):
        """
        [Internal]

        Tries to send value to element using different techniques.
        Meant to be used inside of a loop.

        :param element_function: The function that returns the element that would receive the value.
        :type element_function: function object
        :param key: The value that would be sent to the element.
        :type key: str or selenium.webdriver.common.keys
        :param try_counter: This counter will decide which technique should be used. - **Default:** 0
        :type try_counter: int

        Usage:

        >>> # Calling the method:
        >>> self.try_send_keys(selenium_input, user_value, try_counter)
        """

        action_send_keys = None
        is_active_element  = lambda : self.is_active_element(element_function())

        logger().debug(f"Trying to send keys to element using technique {try_counter}")
        self.wait_until_to( expected_condition = "visibility_of", element = element_function )

        if try_counter == 1:
            element_function().send_keys(Keys.HOME)
            ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.END).key_up(Keys.SHIFT).perform()
            if is_active_element():
                element_function().send_keys(key)
        elif try_counter == 2:
            ActionChains(self.driver).send_keys(Keys.HOME).perform()
            ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.END).key_up(Keys.SHIFT).perform()
            action_send_keys = ActionChains(self.driver).move_to_element(element_function()).send_keys(key)
        elif try_counter == 3:
            element_function().send_keys(Keys.HOME)
            ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.DOWN).key_up(Keys.SHIFT).perform()
            action_send_keys = ActionChains(self.driver).move_to_element(element_function()).send_keys(key)
        else:
            element_function().send_keys(Keys.HOME)
            ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.END).key_up(Keys.SHIFT).perform()
            action_send_keys = ActionChains(self.driver).move_to_element(element_function()).send_keys(key)

        if action_send_keys and is_active_element():
            action_send_keys.perform()


    def is_active_element(self, element):
        """
        [Internal]

        Return true if an element is active status

        :param element: Element to analyse
        :type element: Selenium object

        :return: A list containing a BeautifulSoup object next to the label
        :rtype: List of BeautifulSoup objects
        """

        is_active = self.switch_to_active_element() == element

        if is_active:
            return is_active
        else :
            shadow_input = self.execute_js_selector('input, textarea', self.switch_to_active_element(), get_all=False)
            return shadow_input == element


    def find_label_element(self, label_text, container= None, position = 1, input_field=True, direction=None):
        """
        [Internal]

        Find input element next to label containing the label_text parameter.

        :param label_text: The label text to be searched
        :type label_text: str
        :param container: The main container object to be used
        :type container: BeautifulSoup object

        :return: A list containing a BeautifulSoup object next to the label
        :rtype: List of BeautifulSoup objects

        Usage:

        >>> self.find_label_element("User:", container_object)
        """
        try:
            if container:
                elements = self.filter_label_element(label_text, container, position)
            if elements:
                for element in elements:
                    elem = self.search_element_position(label_text, position, input_field, direction)
                    if elem:
                        return elem

                    #Checking previous and next element:
                    next_sibling = element.find_next_sibling("div")
                    second_next_sibling = next_sibling.find_next_sibling("div")

                    previous_sibling = element.find_next_sibling("div")
                    second_previous_sibling = previous_sibling.find_next_sibling("div")

                    #If current element is tsay and next or second next element is tget or tcombobox => return tget or tcombobox
                    if (hasattr(element, "attrs") and "class" in element.attrs
                        and "tsay" in element.attrs["class"]
                        and (hasattr(next_sibling, "attrs") and "class" in next_sibling.attrs and "id" in next_sibling.attrs
                        and ("tget" in next_sibling.attrs["class"] or "tcombobox" in next_sibling.attrs["class"])
                        and next_sibling.attrs["id"] not in self.used_ids)
                        or (hasattr(second_next_sibling, "attrs") and "class" in second_next_sibling.attrs and "id" in second_next_sibling.attrs
                        and ("tget" in second_next_sibling.attrs["class"] or "tcombobox" in second_next_sibling.attrs["class"])
                        and second_next_sibling.attrs["id"] not in self.used_ids)):

                        if (("tget" in next_sibling.attrs["class"]
                                or "tcombobox" in next_sibling.attrs["class"])
                                and next_sibling.attrs["id"] not in self.used_ids):
                            self.used_ids[next_sibling.attrs["id"]] = container.attrs["id"]
                            return [next_sibling]
                        elif (("tget" in second_next_sibling.attrs["class"]
                                or "tcombobox" in second_next_sibling.attrs["class"])
                                and second_next_sibling.attrs["id"] not in self.used_ids):
                            self.used_ids[second_next_sibling.attrs["id"]] = container.attrs["id"]
                            return [second_next_sibling]
                        else:
                            return[]

                    #If current element is tsay and previous or second previous element is tget or tcombobox => return tget or tcombobox
                    elif (hasattr(element, "attrs") and "class" in element.attrs
                        and "tsay" in element.attrs["class"]
                        and (hasattr(previous_sibling, "attrs") and "class" in previous_sibling.attrs and "id" in previous_sibling.attrs
                        and ("tget" in previous_sibling.attrs["class"] or "tcombobox" in previous_sibling.attrs["class"])
                        and previous_sibling.attrs["id"] not in self.used_ids)
                        or (hasattr(second_previous_sibling, "attrs") and "class" in second_previous_sibling.attrs and "id" in second_previous_sibling.attrs
                        and ("tget" in second_previous_sibling.attrs["class"] or "tcombobox" in second_previous_sibling.attrs["class"])
                        and second_previous_sibling.attrs["id"] not in self.used_ids)):

                        if (("tget" in previous_sibling.attrs["class"]
                                or "tcombobox" in previous_sibling.attrs["class"])
                                and previous_sibling.attrs["id"] not in self.used_ids):
                            self.used_ids[previous_sibling.attrs["id"]] = container.attrs["id"]
                            return [previous_sibling]
                        elif (("tget" in second_previous_sibling.attrs["class"]
                                or "tcombobox" in second_previous_sibling.attrs["class"])
                                and second_previous_sibling.attrs["id"] not in self.used_ids):
                            self.used_ids[second_previous_sibling.attrs["id"]] = container.attrs["id"]
                            return [second_previous_sibling]
                        else:
                            return []

                    #If element is not tsay => return it
                    elif (hasattr(element, "attrs") and "class" in element.attrs
                        and "tsay" not in element.attrs["class"]):
                        return self.search_element_position(label_text)
                        
                #If label exists but there is no element associated with it => return empty list
                if not element:
                    return []
                else:
                    return self.search_element_position(label_text)
            else:
                return []
        except AttributeError:
            return self.search_element_position(label_text)
            
    def log_error(self, message, new_log_line=True, skip_restart=False):
        """
        [Internal]

        Finishes execution of test case with an error and creates the log information for that test.

        :param message: Message to be logged
        :type message: str
        :param new_log_line: Boolean value if Message should be logged as new line or not. - **Default:** True
        :type new_log_line: bool

        Usage:

        >>> #Calling the method:
        >>> self.log_error("Element was not found")
        """

        from tir.technologies.core.events import emit
        emit('webapp.log_error', message=message, new_log_line=new_log_line, skip_restart=skip_restart)

        return
    
        logger().warning(f"Warning log_error {message}")

        if self.config.coverage:
            self.coverage()

        if self.config.smart_test or self.config.debug_log:
            logger().debug(f"***System Info*** in log_error():")
            system_info()

        routine_name = self.config.routine if ">" not in self.config.routine else self.config.routine.split(">")[-1].strip()
        routine_name = routine_name if routine_name else "error"

        stack_item = self.log.get_testcase_stack()
        test_number = f"{stack_item.split('_')[-1]} -" if stack_item else ""
        log_message = f"{test_number} {message}"
        self.message = log_message
        self.expected = False
        self.log.seconds = self.log.set_seconds(self.log.initial_time)
        self.log.initial_time = datetime.today()
        self.log.testcase_seconds = self.log.set_seconds(self.log.testcase_initial_time)
        self.log.ct_method, self.log.ct_number = self.log.ident_test()

        if self.config.new_log:
            self.execution_flow()

        proceed_action = lambda: (
                    (stack_item != "setUpClass") or (stack_item == "setUpClass" and self.restart_counter == 3))

        if self.config.screenshot and proceed_action() and stack_item not in self.log.test_case_log and self.driver:
            self.log.take_screenshot_log(self.driver, stack_item, test_number)

        if new_log_line and proceed_action():
            self.log.new_line(False, log_message)
        if proceed_action() and self.log.has_csv_condition():
            self.log.generate_log()
        self.errors = []
        if not self.config.skip_restart and len(self.log.list_of_testcases()) > 1 and self.config.initial_program != '':
            self.restart()
        elif self.config.coverage and self.config.initial_program != '':
            self.restart()
        else:            
            try:
                self.driver.close()
            except Exception as e:
                logger().exception(f"Warning Log Error Close {str(e)}")

        if self.restart_counter > 2:

            if self.config.num_exec and stack_item == "setUpClass" and self.log.checks_empty_line():
                if not self.num_exec.post_exec(self.config.url_set_end_exec, 'ErrorSetFimExec'):
                    self.restart_counter = 3
                    self.log_error(f"WARNING: Couldn't possible send num_exec to server please check log.")
                
            if (stack_item == "setUpClass") :
                try:
                    self.driver.close()
                except Exception as e:
                    logger().exception(f"Warning Log Error Close {str(e)}")

        if ((stack_item != "setUpClass") or (stack_item == "setUpClass" and self.restart_counter == 3)):
            if self.restart_counter >= 3:
                self.restart_counter = 0
            self.assertTrue(False, log_message)

    def filter_by_tooltip_value(self, element_list, expected_text):
        """
        [Internal]

        Filters elements by finding the tooltip value that is shown when mouseover event
        is triggered.

        :param element_list: The list to be filtered
        :type element_list: Beautiful Soup object list
        :param expected_text: The expected tooltip text.
        :type expected_text: str

        :return: The filtered list of elements.
        :rtype: Beautiful Soup object list

        Usage:

        >>> # Calling the method:
        >>> filtered_elements = self.filter_by_tooltip_value(my_element_list, "Edit")
        """
        return list(filter(lambda x: self.check_element_tooltip(x, expected_text), element_list))

    def check_element_tooltip(self, element, expected_text, contains=False):
        """
        [Internal]

        Internal method of ClickIcon.

        Fires the MouseOver event of an element, checks tooltip text, fires the MouseOut event and
        returns a boolean whether the tooltip has the expected text value or not.

        :param element: The target element object.
        :type element: BeautifulSoup object
        :param expected_text: The text that is expected to exist in button's tooltip.
        :type expected_text: str

        :return: Boolean value whether element has tooltip text or not.
        :rtype: bool

        Usage:

        >>> # Call the method:
        >>> has_add_text = self.check_element_tooltip(button_object, "Add")
        """
        
        has_text = False
        expected_text = re.sub(' ', '', expected_text.lower())
        element_function = False

        if self.webapp_shadowroot():
            tooltip_term = 'wa-tooltip, .po-tooltip'
            if type(element) == Tag:
                element = self.soup_to_selenium(element)
            if self.execute_js_selector('button', element):
                element_function = lambda: self.execute_js_selector('button', element , get_all = False)
            elif element:
                element_function = lambda: element
            if not element:
                return False
            try:
                ActionChains(self.driver).move_to_element(element_function().find_element(By.TAG_NAME, "input")).perform()
            except:
                ActionChains(self.driver).move_to_element(element_function()).perform()
        else:
            tooltip_term = '.ttooltip'
            element_function = lambda: self.driver.find_element(By.XPATH, xpath_soup(element))
            self.driver.execute_script(f"$(arguments[0]).mouseover()", element_function())

        time.sleep(2)
        tooltips = self.driver.find_elements(By.CSS_SELECTOR, tooltip_term)
        if not tooltips:
            tooltips = self.get_current_DOM().select(tooltip_term)
        if tooltips:
            has_text = (len(list(filter(lambda x: expected_text in re.sub(' ', '', x.text.lower()), tooltips))) > 0 if contains else (tooltips[0].text.lower() == expected_text.lower()))
        if element_function:
            try:
                self.driver.execute_script(f"$(arguments[0]).mouseout()", element_function())
            except:
                pass
        return has_text

    def assert_result(self, expected, script_message):
        """
        [Internal]

        Asserts the result based on the expected value.

        :param expected: Expected value
        :type expected: bool

        Usage :

        >>> #Calling the method:
        >>> self.assert_result(True)
        """
        assert_false = self.search_stack('AssertFalse')
        self.expected = expected
        log_message = f"{self.log.ident_test()[1]} - "
        self.log.seconds = self.log.set_seconds(self.log.initial_time)
        self.log.initial_time = datetime.today()

        if self.grid_input or self.grid_check:
            self.log_error("Grid fields were queued for input/check but weren't added/checked. Verify the necessity of a LoadGrid() call.")

        if self.errors:
            
            if self.expected:
                for field_msg in self.errors:
                    log_message += (" " + field_msg)
            else:
                log_message = ""
            
            self.expected = not self.expected

        if self.expected:
            self.message = "" if not self.errors else log_message
            self.log.new_line(True, self.message)
        elif script_message:
            self.message = f"{log_message}{script_message}"
            self.log.new_line(False, self.message)
        else:
            self.message = self.language.assert_false_message if assert_false and not self.errors else log_message
            self.log.new_line(False, self.message)

        if self.log.has_csv_condition():
            self.log.generate_log()

        self.errors = []

        logger().info(self.message) if self.message else None
        
        if self.expected:
            self.assertTrue(True, "Passed")
        else:
            self.assertTrue(False, self.message)

        self.message = ""
            
    def containers_filter(self, containers):
        """
        [Internal]
        Filter and remove tsvg class an return a container_filtered
        
        Usage:

        >>> #Calling the method
        >>> containers = self.containers_filter(containers)
        """
        class_remove = "tsvg"
        container_filtered = []

        for container in containers:
            iscorrect = True
            container_class = list(filter(lambda x: "class" in x.attrs, container.select("div")))
            if list(filter(lambda x: class_remove in x.attrs['class'], container_class)):
                iscorrect = False
            if iscorrect:
                container_filtered.append(container)

        return container_filtered

    def filter_label_element(self, label_text, container, position,
                             twebview=False, label_selector=''):
        """
        [Internal]
        Filter and remove a specified character with regex, return only displayed elements if > 1.

        Usage:

        >>> #Calling the method
        >>> elements = self.filter_label_element(label_text, container)
        """
        elements = None
        text_view_filtered = []
        position -= 1
        if label_selector:
            term = label_selector
        else:
            term = "wa-text-view, wa-checkbox, wa-button, wa-tree"


        sl_term = label_text
        regex = r"(<[^>]*>)?([\?\*\.\:]+)?"
        label_text = re.sub(regex, '', label_text)

        text_view = container.select(term)
        caption_filtred_containers = list(filter(lambda x: hasattr(x, 'caption') and x.get('caption'), text_view))

        if caption_filtred_containers:
            text_view_filtered = list(filter(lambda x: re.sub(regex, '',x['caption']).lower().strip().startswith(label_text.lower().strip()), caption_filtred_containers))
            if len(text_view_filtered) > 1:
                text_view_filtered = list(filter(lambda x: re.sub(regex, '', x['caption']).lower().strip() == (label_text.lower().strip()), caption_filtred_containers))

        if text_view_filtered and len(text_view_filtered)-1 >= position:
            return [text_view_filtered[position]]

        elements = list(map(lambda x: self.find_first_div_parent(x), container.find_all(text=re.compile(f"^{re.escape(label_text)}" + r"([\s\?:\*\.]+)?", re.IGNORECASE))))
        return list(filter(lambda x: self.element_is_displayed(x), elements)) if len(elements) > 1 else elements

    def filter_is_displayed(self, elements):
        """
        [Internal]
        Returns only displayed elements.

        Usage:

        >>> #Calling the method
        >>> elements = self.filter_is_displayed(elements)
        """
        return list(filter(lambda x: self.element_is_displayed(x), elements))


    def element_is_displayed(self, element, twebview=True):
        """
        [Internal]

        """
        if twebview:
            self.switch_to_iframe()

        if type(element) == Tag:
            element_selenium = self.soup_to_selenium(element, twebview=twebview)
        else:
            element_selenium = element

        if element_selenium:
            try:
                return element_selenium.is_displayed()
            except StaleElementReferenceException:
                # Transient elements (e.g. po-loading) can leave the DOM between the lookup and the check.
                logger().debug("element_is_displayed: element is stale, considering it not displayed.")
                return False
        else:
            return False

    def search_text(self, selector, text):
        """
        [Internal]
        Return a element based on text and selector.

        Usage:

        >>> #Calling the method
        >>> element = self.search_text(selector, text)
        """
        container = self.get_current_container()

        if container:
            container_selector = container.select(selector)

            if container_selector:
                self.wait_element_timeout(term=text, scrap_type=enum.ScrapType.MIXED,
                 optional_term=".tsay", timeout=10, step=1, main_container="body", check_error = False)

            return next(iter(list(filter(lambda x: text in re.sub(r"\t|\n|\r", " ", x.text), container_selector))), None)

    def pop_dict_itens(self, dict_, element_id):
        """
        [Internal]
        """
        new_dictionary = {k: v  for k, v in dict_.items() if v == element_id}

        for key in list(new_dictionary.keys()):
            dict_.pop(key)

        return dict_

    def get_program_name(self):
        """
        [Internal]
        """
        stack_item_splited = next(iter(map(lambda x: x.filename.split(self.replace_slash("\\")), filter(lambda x: "TESTSUITE.PY" in x.filename.upper() or "TESTCASE.PY" in x.filename.upper(), inspect.stack()))), None)

        if stack_item_splited:
            get_file_name = next(iter(list(map(lambda x: "TESTSUITE.PY" if "TESTSUITE.PY" in x.upper() else "TESTCASE.PY", stack_item_splited))))

            program_name = next(iter(list(map(lambda x: re.findall(fr"(\w+)(?:{get_file_name})", x.upper()), filter(lambda x: ".PY" in x.upper(), stack_item_splited)))), None)

            if program_name:
                return next(iter(program_name))
            else:
                return None
        else:
            return None

    def GetText(self, string_left="", string_right=""):
        """
        This method returns a string from modal based on the string in the left or right position that you send on parameter.

        If the string_left was filled then the right side content is return.

        If the string_right was filled then the left side content is return.

        If no parameter was filled so the full content is return.

        :param string_left: String of the left side of content.
        :type string_left: str
        :param string_right: String of the right side of content.
        :type string_right: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.GetText(string_left="Left Text", string_right="Right Text")
        >>> oHelper.GetText(string_left="Left Text")
        >>> oHelper.GetText()
        """

        return self.get_text(string_left, string_right)

    def get_text(self, string_left, string_right):
        """

        :param string:
        :return:
        """
        if string_left:
            string = string_left
        else:
            string = string_right

        if string:
            self.wait_element(string)

        container = self.get_current_container()

        labels = container.select('label')

        label = next(iter(list(filter(lambda x: string.lower() in x.text.lower(), labels))))

        return self.get_text_position(label.text, string_left, string_right)

    def get_text_position(self, text="", string_left="", string_right=""):
        """

        :param string_left:
        :param srting_right:
        :return:
        """
        if string_left and string_right:
            return text[len(string_left):text.index(string_right)].strip()
        elif string_left:
            return text[len(string_left):].strip()
        elif string_right:
            return text[:-len(string_right)].strip()
        else:
            return text.strip()

    def wait_until_to(self, expected_condition = "element_to_be_clickable", element = None, locator = None , timeout=False):
        """
        [Internal]
        
        This method is responsible for encapsulating "wait.until".
        """

        expected_conditions_dictionary = {

            "element_to_be_clickable" : EC.element_to_be_clickable,
            "presence_of_all_elements_located" : EC.presence_of_all_elements_located,
            "visibility_of" : EC.visibility_of,
            "alert_is_present" : EC.alert_is_present,
            "visibility_of_element_located" : EC.visibility_of_element_located
        }

        if not element and expected_condition != "alert_is_present" : self.log_error("Error method wait_until_to() - element is None")

        element = xpath_soup(element) if locator == By.XPATH else element

        if timeout:
            setattr(self.wait, '_timeout', self.config.time_out / 10)

        try:

            if locator:
                self.wait.until(expected_conditions_dictionary[expected_condition]((locator, element)))
            elif element:
                self.wait.until(expected_conditions_dictionary[expected_condition]( element() ))
            elif expected_condition == "alert_is_present":
                self.wait.until(expected_conditions_dictionary[expected_condition]())

        except TimeoutException as e:
            logger().exception(f"Warning waint_until_to TimeoutException - Expected Condition: {expected_condition}")
            pass
        except StaleElementReferenceException as e:
            logger().exception(f"Element is stale, skipping...")
            pass

        if timeout:
            setattr(self.wait, '_timeout', self.config.time_out)
    
    def get_release(self):
        """
        Gets the current release of the Protheus.

        :return: The current release of the Protheus.
        :type: str
        
        Usage:

        >>> # Calling the method:
        >>> oHelper.get_release()
        >>> # Conditional with method:
        >>> # Situation: Have a input that only appears in release greater than or equal to 12.1.023
        >>> if self.oHelper.get_release() >= '12.1.023':
        >>>     self.oHelper.SetValue('AK1_CODIGO', 'codigoCT001')
        """

        return self.log.release

    def try_click(self, element):
        """
        [Internal]
        """
        try:
            self.soup_to_selenium(element).click()
        except:
            pass

    def open_csv(self, csv_file, delimiter, column, header, filter_column, filter_value):
        """
        Returns a dictionary when the file has a header in another way returns a list
        The folder must be entered in the CSVPath parameter in the config.json. Ex:

        .. note::
            This method return data as a string if necessary use some method to convert data like int().

        >>> config.json
        >>> CSVPath : 'C:\\temp'

        :param csv_file: .csv file name
        :type csv_file: str
        :param delimiter: Delimiter option such like ';' or ',' or '|'
        :type delimiter: str
        :param column: To files with Header is possible return only a column by header name or Int value for no header files 
        :type column: str
        :param header: Indicate with the file contains a Header or not default is Header None
        :type header: bool
        :param filter_column: Is possible to filter a specific value by column and value content, if value is int starts with number 1
        :type filter_column: str or int
        :param filter_value: Value used in pair with filter_column parameter
        :type filter_value: str

        >>> # Call the method:
        >>> file_csv = test_helper.OpenCSV(delimiter=";", csv_file="no_header.csv")

        >>> file_csv_no_header_column = self.oHelper.OpenCSV(column=0, delimiter=";", csv_file="no_header_column.csv")

        >>> file_csv_column = self.oHelper.OpenCSV(column='CAMPO', delimiter=";", csv_file="header_column.csv", header=True)

        >>> file_csv_pipe = self.oHelper.OpenCSV(delimiter="|", csv_file="pipe_no_header.csv")

        >>> file_csv_header = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True)

        >>> file_csv_header_column = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True)

        >>> file_csv_header_pipe = self.oHelper.OpenCSV(delimiter="|", csv_file="pipe_header.csv", header=True)

        >>> file_csv_header_filter = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True, filter_column='CAMPO', filter_value='A00_FILIAL')

        >>> file_csv _no_header_filter = self.oHelper.OpenCSV(delimiter=";", csv_file="no_header.csv", filter_column=0, filter_value='A00_FILIAL')
        """

        has_header = 'infer' if header else None
        
        if self.config.csv_path:
            data = pd.read_csv(self.replace_slash(f"{self.config.csv_path}\\{csv_file}"), sep=delimiter, encoding='latin-1', error_bad_lines=False, header=has_header, index_col=False, dtype=str)
            df = pd.DataFrame(data)
            df = df.dropna(axis=1, how='all')

            filter_column_user = filter_column
            
            if filter_column and filter_value:
                if isinstance(filter_column, int):
                    filter_column_user = filter_column - 1
                df = self.filter_dataframe(df, filter_column_user, filter_value)
            elif (filter_column and not filter_value) or (filter_value and not filter_column):
                logger().warning('WARNING: filter_column and filter_value is necessary to filter rows by column content. Data wasn\'t filtered')
                
            return self.return_data(df, has_header, column)
        else:
            self.log_error("CSV Path wasn't found, please check 'CSVPath' key in the config.json.")

    def filter_dataframe(self, df, column, value):
        """
        [Internal]
        """
        return df[df[column] == value]

    def return_data(self, df, has_header, column):
        """
        [Internal]
        """
        if has_header == 'infer':
            return df[column].to_dict() if column else df.to_dict()
        else:
            return df[column].values.tolist() if isinstance(column, int) else df.values.tolist()

    def open_url_coverage(self, url='', initial_program='', environment=''):
        """
        [Internal]
        Open a webapp url with line parameters
        :param url: server url.
        :type url: str
        :param initial_program: program name.
        :type initial_program: str
        :param environment: environment server.
        :type environment: str
        Usage:
        >>> # Call the method:  
        >>> self.open_url_coverage(url=self.config.url, initial_program=initial_program, environment=self.config.environment)
        """
        self.driver_get(url=f"{url}/?StartProg=CASIGAADV&A={initial_program}&Env={environment}") 
        
    def returns_printable_string(self, string):
        """
        Returns a string only is printable characters
        [Internal]
        :param string: string value
        :type string: str
        """
        return "".join(list(filter(lambda x: x.isprintable(), string)))

    def get_config_value(self, json_key):
        """

        :param json_key: Json Key in config.json
        :type json_key: str
        :return: Json Key item in config.json
        """
        json_key = json_key.lower()

        config_dict = dict((k.lower(), v) for k, v in self.config.json_data.items())

        if list(filter(lambda x: json_key in x, config_dict.keys())):
            return config_dict[json_key]
        else:
            self.log_error("Doesn't contain that key in json object")

    def check_mot_exec(self):
        """
        Check MotExec key content
        
        :return:
        """
        m = re.match(pattern='((^TIR$)|(^TIR_))', string=self.config.issue)
        if m:
            self.driver.close()
            self.assertTrue(False, f'Current "MotExec" are using a reserved word: "{m.group(0)}", please check "config.json" key and execute again.')

    def report_comparison(self, base_file="", current_file=""):
        """

        Compare two reports files and if exists show the difference between then if exists.

        .. warning::
            Important to use BaseLine_Spool key in config.json to work appropriately. Baseline_Spool is the path of report spool in yout environment

        .. warning::
            Some words are changed to this pattern below:

            'Emissão: 01-01-2015'
            'Emision: 01-01-2015'
            'DT.Ref.: 01-01-2015'
            'Fc.Ref.: 01-01-2015'
            'Hora...: 00:00:00'
            'Hora Término: 00:00:00'
            '/' to '@'

            Only .xml

            'encoding=""'
            '"DateTime">2015-01-01T00:00:00'
            'ss:Width="100"'

        :param base_file: Base file that reflects the expected. If doesn't exist make a copy of auto and then rename to base
        :param current_file: Current file recently impressed, this file is use to generate file_auto automatically.
        :return: None

        >>> # File example:
        >>> # acda080rbase.##r
        >>> # acda080rauto.##r
        >>> # Calling the method:
        >>> self.oHelper.ReportComparison(base_file="acda080rbase.##r", current_file="acda080rauto.##r")
        """

        message = ""

        if not self.config.baseline_spool:
            self.log_error("No path in BaseLine_Spool in config.json! Please make sure to put a valid path in this key")

        if not current_file:
            self.log_error("Report current file not found! Please inform a valid file")
        else:
            auto_file = self.create_auto_file(current_file)
            logger().warning(
                self.replace_slash(f'We created a "auto" based in current file in "{self.config.baseline_spool}\\{current_file}". please, if you dont have a base file, make a copy of auto and rename to base then run again.'f'We created a "auto" based in current file in "{self.config.baseline_spool}\\{current_file}". please, if you dont have a base file, make a copy of auto and rename to base then run again.'))
            self.check_file(base_file, current_file)

            with open(self.replace_slash(f'{self.config.baseline_spool}\\{base_file}')) as base_file:
                with open(auto_file) as auto_file:
                    for line_base_file, line_auto_file in zip(base_file, auto_file):
                        if line_base_file != line_auto_file:
                            logger().warning("Make sure you are comparing two treated files")
                            message = f'Base line content: "{line_base_file}" is different of Auto line content: "{line_auto_file}"'
                            self.errors.append(message)
                            break

    def create_auto_file(self, file=""):
        """

        :param file:
        :return:
        """

        file_extension = file[-4:].lower()

        full_path = self.replace_slash(f'{self.config.baseline_spool}\\{file}')

        auto_file_path = self.replace_slash(f'{self.config.baseline_spool}\\{next(iter(file.split(".")))}auto{file_extension}')

        if pathlib.Path(f'{auto_file_path}').exists():
            pathlib.Path(f'{auto_file_path}').unlink()

        with open(full_path) as file_obj:
            readlines = file_obj.readlines()

            for line in readlines:
                content = self.sub_string(line, file_extension)

                with open(
                            self.replace_slash(rf'{self.config.baseline_spool}\\{next(iter(file.split(".")))}auto{file_extension}'),
                            "a") as write_file:
                        write_file.write(content)

        logger().warning(
                f'Auto file created in: "{auto_file_path}"')

        return auto_file_path

    def sub_string(self, line, file_extension):
        """

        :param line:
        :param file_extension:
        :return:
        """

        if not file_extension == '.xml':

            emissao = re.search(r'(Emissão: )(?:(\d{2}-\d{2}-\d{4}))', line)

            emision = re.search(r'(Emision: )(?:(\d{2}-\d{2}-\d{4}))', line)

            dtref = re.search(r'(DT\.Ref\.: )(?:(\d{2}-\d{2}-\d{4}))', line)

            fcref = re.search(r'(Fc\.Ref\.: )(?:(\d{2}-\d{2}-\d{4}))', line)

            hora = re.search(r'(Hora\.\.\.: )(?:(\d{2}:\d{2}:\d{2}))', line)

            hora_termino = re.search(r'(Hora Término: )(?:(\d{2}:\d{2}:\d{2}))', line)

            slash = re.search(r'(/)', line)

            if emissao:
                line = re.sub(emissao.group(0), 'Emissão: 01-01-2015', line)
            if emision:
                line = re.sub(emision.group(0), 'Emision: 01-01-2015', line)
            if dtref:
                line = re.sub(dtref.group(0), 'DT.Ref.: 01-01-2015', line)
            if fcref:
                line = re.sub(fcref.group(0), 'Fc.Ref.: 01-01-2015', line)
            if hora:
                line = re.sub(hora.group(0), 'Hora...: 00:00:00', line)
            if hora_termino:
                line = re.sub(hora_termino.group(0), 'Hora Término: 00:00:00', line)
            if slash:
                line = re.sub(slash.group(0), '@', line)

        else:

            encoding = re.search(r'(encoding=)(?:("UTF-8")|(""))', line)

            datetime = re.search(r'("DateTime">)(?:(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}))', line)

            width = re.search(r'(ss:Width=)"(?:(\d+))"', line)

            if encoding:
                line = re.sub(encoding.group(0), 'encoding=""', line)
            if datetime:
                line = re.sub(datetime.group(0), '"DateTime">2015-01-01T00:00:00', line)
            if width:
                line = re.sub(datetime.group(0), 'ss:Width="100"', line)

        return line

    def check_file(self, base_file="", current_file=""):
        """

        :param base_file:
        :param current_file:
        :return:
        """

        if not base_file:
            base_file = None

        if not pathlib.Path(self.replace_slash(f'{self.config.baseline_spool}\\{base_file}')).exists():
            self.log_error("Base file doesn't exist! Please confirm the file name and path. Now you can use auto file to rename to base.")

        if not pathlib.Path(self.replace_slash(f'{self.config.baseline_spool}\\{current_file}')).exists():
            self.log_error("Current file doesn't exist! Please confirm the file name and path.")

    def set_multilanguage(self):

        soup = self.get_current_DOM()
        po_select = next(iter(soup.select(".po-select-container")), None)
        if po_select:
            span_label = next(iter(po_select.select('span')), None)
            if span_label:
                language = self.return_select_language()
                if not span_label.text.lower() in language:
                    self.set_language_poui(language, po_select)

    def set_language_poui(self, language, container):

        icon = next(iter(list(filter(lambda x: "class" in x.attrs, container.select('span')))), None)
        if icon:
            icon_element = self.soup_to_selenium(icon)
            icon_element.click()

            container_ul = next(iter(container.select('ul')), None)
            if container_ul:
                item = next(iter(list(filter(lambda x: x.text.lower() in language ,container_ul.select('li')))), None)
                element = self.soup_to_selenium(item)
                element.click()

    def return_select_language(self):

        if self.config.language == 'pt-br':
            language = ['português', 'portugués', 'portuguese']
        elif self.config.language == 'es-es':
            language = ['espanhol', 'español', 'spanish']
        elif self.config.language == 'en-us':
            language = ['inglês', 'inglés', 'english']

        return language

    def get_grid_content(self, grid_number, grid_element):
        """

        :param grid_number:
        :param grid_element:
        :return:
        """

        grid_number -= 1

        grid = self.get_grid(grid_number, grid_element)

        return grid.select('tbody tr')


    def LengthGridLines(self, grid):
        """
        Returns the length of the grid.
        :return:
        """
        
        return len(grid)


    def ClickMenu(self, menu_item):
        """
        Clicks on the menuitem of POUI component.
        https://po-ui.io/documentation/po-menu?view=doc

        :param menu_item: The Menu item name
        :type label_name: str

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickMenu("Contracts")
        """
        menu = ''
        logger().info(f"Clicking on {menu_item}")
        self.wait_element(term="[class='po-menu']")
        endtime = time.time() + self.config.time_out
        while(not menu and time.time() < endtime):
            po_menu = next(iter(self.web_scrap(term="[class='po-menu']", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body')), None)
            if po_menu:
                po_menu_item = po_menu.select('div[class*="po-menu-item"]')
                po_menu_item_filtered = list(filter(lambda x: EC.element_to_be_clickable((By.XPATH, xpath_soup(x))), po_menu_item))
                po_menu_item_filtered = list(filter(lambda x: menu_item.lower() in x.text.lower(), po_menu_item_filtered))

                if len(po_menu_item_filtered) > 1:
                    menu = next(iter(list(filter(lambda x: x.attrs['class'][0] == 'po-menu-item' , po_menu_item_filtered))))
                else:
                    menu = next(iter(po_menu_item_filtered), None)
            
        if not menu:
            self.log_error("Couldn't find any labels.")

        self.poui_click(menu)

    def input_value(self, field: str, value: str, position: int, exec_enter_tab: bool = True):
        """
        Filling input component of POUI.
        https://po-ui.io/documentation/po-input

        When ``value`` is a **boolean**, the method automatically redirects to
        :meth:`click_radio`, toggling the po-radio element that matches ``field``
        to the desired state (``True`` = selected, ``False`` = deselected).
        In this case the ``exec_enter_tab`` parameter is ignored.

        When the field identified by the label (see :meth:`_identify_filter_field`) is a **po-select**,
        the method automatically redirects to :meth:`click_select`, choosing the option by its text.
        In this case the ``exec_enter_tab`` parameter is ignored.

        :param field: Input text title that you want to fill, or the visible label
            of the radio button when ``value`` is a boolean.
        :type field: str
        :param value: Value to fill in the input. If a **bool** is passed, the method
            delegates to :meth:`click_radio` using the boolean as the desired state.
        :type value: str or bool
        :param position: Position which element is located. - **Default:** 1
        :type position: int
        :param exec_enter_tab: Defines whether the ENTER and TAB keys will be sent
            after filling in the field. Ignored when ``value`` is a boolean. - **Default:** True
        :type exec_enter_tab: bool

        Usage:

        >>> # Fill a regular text input:
        >>> oHelper.input_value('Name', 'Test')
        >>> # Toggle a radio button (delegates to click_radio):
        >>> oHelper.input_value('Status', True)
        >>> oHelper.input_value('Status', False)
        :return: None
        """

        if isinstance(value, bool):
            self.click_radio(field, value, position)
            return

        # Fields that changed from po-input to po-select keep working with input_value.
        field_type, _ = self._identify_filter_field(field)
        if field_type == 'po-select':
            logger().info(f"Field '{field}' is a po-select, redirecting to click_select.")
            self.click_select(field, value, position)
            return

        logger().info(f"Input Value in:'{field}'")

        success = False

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not success:

            input_field = self.return_input_element(field, position, term=self.elements_terms.get('input'))

            if not input_field:
                logger().debug(f"input_value: return_input_element returned empty for field='{field}', retrying...")
                continue

            try:
                self.switch_to_iframe()

                input_field_element = lambda: self.soup_to_selenium(input_field)

                self._click_input(input_field)
                input_field_element().clear()
                input_field_element().send_keys(value)

                if self.switch_to_active_element() == input_field_element() and exec_enter_tab:
                    time.sleep(1)
                    ActionChains(self.driver).key_down(Keys.ENTER).perform()
                    time.sleep(1)
                    ActionChains(self.driver).key_down(Keys.TAB).perform()

                time.sleep(2)
                success = self.get_web_value(input_field_element()).strip() != ''

            except Exception as e:
                logger().debug(f"input_value: exception during field interaction -  field='{field}', value='{value}', position={position}, input_field type={type(input_field).__name__}")
                logger().debug(f'Exception: {str(e)}')

    def _click_input(self, input_element):
        """
        [Internal]
        
        Clicks on an input element with retry logic and focus management.
        Handles both BeautifulSoup Tag objects and Selenium WebElement objects.
        
        :param input_element: The input element to click. Can be BeautifulSoup Tag or Selenium WebElement
        :type input_element: Union[bs4.element.Tag, WebElement]
        
        :return: None
        :rtype: None
        
        Usage:
        
        >>> # Click on input element
        >>> input_element = self.return_input_element('Name', 1, term='input')
        >>> self._click_input(input_element)
        """
        
        is_input_element_tag = isinstance(input_element, Tag)
        success = False

        if is_input_element_tag:
            element_selenium = lambda: self.soup_to_selenium(input_element, twebview=True)
        else:
            element_selenium = lambda: input_element

        max_attempts = 4
        click_attempts = 1
        while click_attempts <= max_attempts and not success:
            try:
                logger().debug(f"Trying to click input element. Attempt {click_attempts}/{max_attempts}.")

                self.scroll_to_element(element_selenium())
                if is_input_element_tag:
                    self.wait_until_to(expected_condition="element_to_be_clickable", element=input_element, locator=By.XPATH)
                self.set_element_focus(element_selenium())
                if is_input_element_tag:
                    self.wait_until_to(expected_condition="element_to_be_clickable", element=input_element, locator=By.XPATH)
                self.click(element_selenium())

                if element_selenium() == self.switch_to_active_element():
                    success = True
            except Exception as e:
                logger().debug(f"Error clicking input element: {str(e)}")
                time.sleep(0.5)
            finally:
                click_attempts += 1

        if not success:
            logger().debug(f"Couldn't click the input element.")

    def return_input_element(self, field=None, position=1, term=None):
        """
        [Internal]
        Returns input element based on field
        """

        position -= 1
        input_field = ''
        self.twebview_context = True
        self.wait_element(term=term)

        endtime = time.time() + self.config.time_out
        while(not input_field and time.time() < endtime):
            po_input = self.get_container_elements(selector=term, select_all=True, filter_displayeds=True)
            if po_input:
                # 1 - By text container
                inputs_with_container = list(filter(lambda x: x.find_parent('po-field-container') and \
                                                             x.find_parent('po-field-container').select('span, label')
                                                  , po_input))
                
                field_containers = list(map(lambda x: x.find_parent('po-field-container').select('span, label')[0]
                                           , inputs_with_container))
                
                field_containers = list(filter(lambda x: self.element_is_displayed(x)
                                               , field_containers))
                
                po_input_text = list(filter(lambda x: field.lower() in x.text.lower(), field_containers))

                # 2 - By element text
                if not po_input_text:
                    po_input_text = list(filter(lambda x: field.lower() in x.text.lower(), po_input))
                
                # 3- by placeholder
                if not po_input_text:
                    po_input_text = list(filter(lambda x: field.lower() in x.get('placeholder').lower()
                                                    if x.get('placeholder') else None, po_input))
                if po_input_text:
                    if len(po_input_text) >= position:
                        po_input_text = po_input_text[position]
                        if po_input_text.name != 'input' and po_input_text.find_parent('po-field-container'):
                            input_field = next(iter(po_input_text.find_parent('po-field-container').select('input')), None)
                        else:
                            input_field = po_input_text

        if not input_field:
            self.log_error("Couldn't find input.")

        return input_field

    def return_main_element(self, field, position, selector, container):
        """

        :return:
        """
        po_component = self.get_container_elements(selector, filter_displayeds=True)
        if po_component:
            if container:
                po_component_filtered = list(
                    filter(lambda x: x.find('po-field-container').select('span, label') != [], po_component))
                po_component_span = list(filter(lambda x: field.lower() in x.text.lower(), list(
                    map(lambda x: x.find('po-field-container').select('span, label')[0], po_component_filtered))))
            else:
                po_component_span = list(filter(lambda x: field.lower() in x.text.lower(), po_component))

                # Prefers elements whose text is equal to the field (e.g. "Liquidar" instead of "Reliquidar").
                # Falls back to the "contains" result when there are not enough exact matches for the position.
                exact_match = list(filter(lambda x: x.text.strip().lower() == str(field).strip().lower(), po_component_span))
                if len(exact_match) > position:
                    po_component_span = exact_match
                    logger().debug(f"'{field}': exact match")
                elif po_component_span:
                    logger().debug(f"'{field}': partial match")

                if len(po_component_span) > 1:
                    has_index = list(filter(lambda x: self.return_index_element(x), po_component_span))
                    if has_index:
                        po_component_span = has_index

            if po_component_span and len(po_component_span) >= position:
                po_component_span = po_component_span[position]
                return next(iter(po_component_span.find_parent('po-field-container')), None) if container else po_component_span

    def return_index_element(self, element):
        if hasattr(element.find_parent('div', {'tabindex': '-1'}), 'attr'):
            return element if element.find_parent('div', {'tabindex': '-1'}) else None

    def _po_loading(self, selector: str = '', timeout_appear: int = 15) -> None:
        """
        [Internal]
        
        Waits for po-loading component to disappear, indicating that the page loading is complete.
        
        Searches within a specified container (or entire body if not specified) and waits for 
        the po-loading element to be absent from the DOM.
        
        Behavior:
        - Waits up to 15 seconds for po-loading to appear
        - If found: waits for it to disappear (using config.timeout)
        - If not found: continues without error
        
        :param selector: CSS selector of the container to monitor. If empty, searches entire body. - **Default:** '' (empty string)
        :type selector: str
        
        :return: None
        :rtype: None
        
        Usage:
        
        >>> # Wait for loading to complete in entire page
        >>> self._po_loading()
        >>> # Wait for loading to complete within a specific dialog
        >>> self._po_loading('wa-dialog')
        """

        logger().info("Waiting loading...")

        main_container = selector or 'body'
        term_loading = 'po-loading'
        
        # Wait up to 15 seconds for po-loading to appear
        loading_found = self.wait_element_timeout(
            term=term_loading,
            scrap_type=enum.ScrapType.CSS_SELECTOR,
            timeout=timeout_appear,
            main_container=main_container,
            twebview=True
        )
        
        # If po-loading was found, wait for it to disappear
        if loading_found:
            logger().info("Po-loading found. Waiting for it to disappear...")
            self.wait_element(
                term=term_loading,
                scrap_type=enum.ScrapType.CSS_SELECTOR,
                presence=False,
                main_container=main_container,
                check_error=False,
                twebview=True
            )
        else:
            logger().info("Po-loading not found, continuing without waiting...")
            return

        logger().info("Loading finished!")
        
    @staticmethod
    def _match_option(value, options):
        """
        [Internal]

        Chooses an option for a value: equal text first, then text that starts with the value.
        Only enabled options are considered.

        :param value: Value informed by the script.
        :type value: str
        :param options: Options as (text, enabled) tuples, in screen order.
        :type options: list[tuple[str, bool]]
        :return: (level, index, candidates), where level is 'exact' or 'starts_with', index is the
                 position in `options` of the first candidate and candidates is how many options
                 matched at that level. None if no enabled option matches.
        :rtype: tuple or None

        Usage:

        >>> PouiInternal._match_option('D MG 01', [('Filial', False), ('D MG 01 -Filial BELO HOR', True)])
        ('starts_with', 1, 1)
        """
        # Options and values are compared without edge spaces and case.
        normalize = lambda text: str(text).strip().lower()
        wanted = normalize(value)
        enabled = [(index, normalize(text))
                   for index, (text, is_enabled) in enumerate(options) if is_enabled]

        for level, test in (('exact', lambda text: text == wanted),
                            ('starts_with', lambda text: text.startswith(wanted))):
            candidates = [index for index, text in enabled if test(text)]
            if candidates:
                return level, candidates[0], len(candidates)

        return None

    @staticmethod
    def _multiselect_param_error(field, value, select_all):
        """
        [Internal]

        Validates the value/select_all combination of a multiselect call.

        :param field: Visible label of the multiselect.
        :type field: str
        :param value: Option text or list of option texts.
        :type value: str or list
        :param select_all: Whether all options were requested.
        :type select_all: bool
        :return: The error message, or None when the combination is valid.
        :rtype: str or None

        Usage:

        >>> PouiInternal._multiselect_param_error('Filial', ['D MG 01', ' '], False)
        "Couldn't select options of multiselect 'Filial': inform 'value' or set 'select_all' to True."
        """
        items = value if isinstance(value, list) else [value]
        blanks = [not str(item).strip() for item in items]

        if select_all:
            if blanks and not all(blanks):
                return f"Couldn't select options of multiselect '{field}': 'select_all' can't be used together with 'value'."
            return None

        if not blanks or any(blanks):
            return f"Couldn't select options of multiselect '{field}': inform 'value' or set 'select_all' to True."

        return None

    def click_select(self, field, value, position):
        """
        [Internal]

        Selects an option of a POUI select component.
        The option is chosen by equal text first, then by text that starts with the value.
        Only enabled options are considered and the selection is checked against the chosen option text.

        :param field: Combo text title that you want to click.
        :type field: str
        :param value: Value that you want to select in Combo.
        :type value: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        :return: None
        :rtype: None

        Usage:

        >>> # Calling the method:
        >>> self.click_select('Filial', 'D MG 01', 1)
        """

        main_element = None
        trated_field = field.strip()
        value = str(value).strip()
        select_bs = []
        success = False

        if not self.config.poui:
            self.twebview_context = True

        logger().info(f"Clicking on {field}")
        self.wait_element(term='po-select')
        endtime = time.time() + self.config.time_out
        failed_attempts = 0
        while (not success and time.time() < endtime):
            po_select_bs = self.web_scrap(term='po-select', scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body')

            if po_select_bs:
                select_element_filtred = next(iter(list(filter(lambda x: self.filter_label_element(trated_field, x, position), po_select_bs))), None)
                if select_element_filtred:
                    self.switch_to_iframe()
                    select_bs = select_element_filtred.find_next('select')
                    if select_bs:
                        combo = self.return_combo_object(select_bs, shadow_root=False)
                        if combo is not None:
                            try:
                                # Centering avoids the fixed header of the filter panel covering the select.
                                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", combo._el)
                                # select_combo picks the equal text first, then the one that starts with the value,
                                # and returns the text of the chosen option (None if nothing matches).
                                chosen_text = self.select_combo(combo, value, shadow_root=False)
                                if chosen_text:
                                    current_option = self.return_selected_combo_value(select_bs, shadow_root=False)
                                    success = current_option == chosen_text
                            except (ElementClickInterceptedException, StaleElementReferenceException) as error:
                                # Leaves success as False so the loop tries again until time_out.
                                logger().debug(f"Field {field}: select click not performed ({type(error).__name__}). Trying again")
                            if success:
                                logger().info(f"Field {field}: value {value} selected option: {chosen_text}")

            if not success:
                failed_attempts += 1
                # The select gives no signal of being covered by the user guide popover, so the only
                # reference is that the selection did not stick. The popover is checked every 3rd failure.
                if failed_attempts % 3 == 0:
                    self._close_user_guide(single_check=True)

                # Avoids spinning on the DOM while the options are not ready or the selection did not stick.
                time.sleep(0.3)

        if not success:
            self.log_error(f"Couldn't set {field}. Please check it")


    def click_multiselect(self, field, value, position, select_all):
        """
        [Internal]

        Handles a POUI multiselect component.
        https://po-ui.io/documentation/po-multiselect

        The parameters are validated before any click. The field is located by its label and the options
        list is opened by clicking on the field. Previous selections are removed once, before the first
        value. Each value is typed in the search field and its option is chosen by equal text first, then
        by text that starts with the value, among the visible and enabled options. At the end the search
        field is emptied, the marked options are compared with the expected ones and the list is closed.

        :param field: Visible label of the multiselect.
        :type field: str
        :param value: Option text or list of option texts.
        :type value: str or list[str]
        :param position: Position of the multiselect when more than one has the same label.
        :type position: int
        :param select_all: Whether all options were requested.
        :type select_all: bool

        :return: None
        :rtype: None

        Usage:

        >>> # Calling the method:
        >>> self.click_multiselect('Filial', ['D MG 01', 'D MG 02'], 1, False)
        """
        error_message = self._multiselect_param_error(field, value, select_all)
        if error_message:
            self.log_error(error_message)
            return

        values = [str(item).strip() for item in value] if isinstance(value, list) else [str(value).strip()]
        logger().info(f"Clicking on Multiselect: {field}. Values: {values}. Select all: {select_all}")

        if not self._set_multiselect_list_visibility(field, position, opened=True):
            return

        if not self._clear_multiselect_search(field, position):
            return

        normalize = lambda text: str(text).strip().lower()
        option_text = lambda option: (option.select_one('span.po-item-list__label') or option).text.strip()
        # An option is shown when it has neither the hidden attribute nor display none.
        is_visible = lambda option: not option.has_attr('hidden') and \
            'display:none' not in (option.get('style') or '').replace(' ', '').lower()
        def click_element(element):
            click_endtime = time.time() + self.config.time_out

            while time.time() < click_endtime:
                try:
                    selenium_element = self.soup_to_selenium(element, twebview=True)
                    if self.click(selenium_element, click_type=enum.ClickType.SELENIUM) is not False:
                        return True

                    # Base.click scrolls the element to the top, which can leave it under the fixed header of the
                    # filter panel and make the click fail. So the element is centered and clicked here.
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", selenium_element)
                    selenium_element.click()
                    return True
                except Exception as error:
                    logger().debug(f"Field {field}: click not performed ({type(error).__name__}). Trying again")
                    time.sleep(0.3)

            return False

        def read_state():
            # The DOM is read again on every call because the framework recreates the component.
            # The "Select all" item is located by its attribute and never by its displayed text.
            multiselect = self._get_multiselect(field, position)
            if multiselect is None:
                return None

            item = multiselect.select_one('li[cdkoption=selectAll]')
            label = item.select_one('span.po-item-list__label') if item is not None else None
            options = multiselect.select('li[role=option]:not([cdkoption])')

            return {
                'item': item,
                'checked': item.get('aria-checked') if item is not None else None,
                'text': label.text.strip() if label is not None else '',
                'options': options,
                'marked': [option for option in options if option.get('aria-selected') == 'true']
            }

        state = read_state()
        if state is None:
            return

        # Only a string equal to the item text counts as a request (case and edge spaces are ignored).
        select_all_requested = select_all or \
            (state['item'] is not None and isinstance(value, str) and
             normalize(value) == normalize(state['text']))

        if select_all_requested:
            # Select all: the item is clicked only when it is not checked, because a click on a checked
            # item removes every selection.
            if not self._clear_multiselect_search(field, position):
                return

            endtime = time.time() + self.config.time_out
            clicked = False
            all_marked = False

            while not all_marked and time.time() < endtime:
                state = read_state()
                if state is None:
                    return

                if state['item'] is None:
                    break

                if state['checked'] == 'true':
                    all_marked = bool(state['options']) and len(state['marked']) == len(state['options'])
                elif not clicked:
                    click_element(state['item'])
                    clicked = True

                if not all_marked:
                    time.sleep(0.3)

            if not all_marked:
                self.log_error(f"Couldn't select all options of multiselect '{field}'.")
                return

            logger().info(f"Field {field}: Select all used.")
        else:
            # Initial cleanup, once per call: the "Select all" item state is read before each click and the
            # next click only happens after the state changes ("false" needs no click, "true" needs one,
            # "mixed" needs two).
            endtime = time.time() + self.config.time_out
            cleaned = False

            while not cleaned and time.time() < endtime:
                state = read_state()
                if state is None:
                    return

                if not state['marked']:
                    cleaned = True
                    continue

                if state['item'] is None:
                    break

                previous_checked = state['checked']
                click_element(state['item'])

                while time.time() < endtime:
                    current = read_state()
                    if current is None:
                        return
                    if current['checked'] != previous_checked:
                        break
                    time.sleep(0.3)

            if not cleaned:
                self.log_error(f"Couldn't remove the previous selections of multiselect '{field}'.")
                return

            # Values: each one is typed in the search field and its option is chosen among the visible ones.
            chosen_texts = []

            for item in values:
                visible = None

                # Each helper logs its own error, so a failure here must stop the flow without a second error.
                if not self._clear_multiselect_search(field, position):
                    return

                multiselect = self._get_multiselect(field, position)
                if multiselect is None:
                    return

                search_field = multiselect.select_one('input.po-listbox-search-input')
                if search_field is None:
                    self.log_error(f"Couldn't find the search field of multiselect '{field}'.")
                    return

                self.soup_to_selenium(search_field, twebview=True).send_keys(item)
                endtime = time.time() + self.config.time_out

                # Wait until the list is filtered: the field holds the typed text and every visible
                # option starts with it.
                while visible is None and time.time() < endtime:
                    multiselect = self._get_multiselect(field, position)
                    search_field = multiselect.select_one('input.po-listbox-search-input') if multiselect is not None else None

                    if search_field is not None:
                        # The typed text lives in the element property, not in the DOM snapshot.
                        typed = self.soup_to_selenium(search_field, twebview=True).get_attribute('value')
                        listed = [option for option in multiselect.select('li[role=option]:not([cdkoption])')
                                  if is_visible(option)]

                        if typed == item and all(normalize(option_text(option)).startswith(normalize(item))
                                                 for option in listed):
                            visible = listed
                            continue

                    time.sleep(0.3)

                options = [(option_text(option), option.get('aria-disabled') != 'true') for option in visible] if visible else []
                match = self._match_option(item, options)

                if match is None:
                    self.log_error(f"Couldn't find option '{item}' in multiselect '{field}'.")
                    return

                level, index, candidates = match
                chosen_text = options[index][0]
                level_text = 'exact match' if level == 'exact' else 'starts with'

                if candidates > 1:
                    logger().warning(f"Field {field}: value {item} matched {candidates} options by {level_text}. "
                                     f"Using the first one: {chosen_text}")

                # An option that is already marked is not clicked, because a click would unmark it.
                if visible[index].get('aria-selected') != 'true':
                    click_element(visible[index])
                    endtime = time.time() + self.config.time_out
                    marked = False

                    # A failure to get marked is reported by the final check.
                    while not marked and time.time() < endtime:
                        multiselect = self._get_multiselect(field, position)
                        if multiselect is None:
                            break

                        listed = [option for option in multiselect.select('li[role=option]:not([cdkoption])')
                                  if is_visible(option)]
                        marked = index < len(listed) and listed[index].get('aria-selected') == 'true'

                        if not marked:
                            time.sleep(0.3)

                logger().info(f"Field {field}: value {item} matched by {level_text}. Selected option: {chosen_text}")
                chosen_texts.append(chosen_text)

            # Final check: the marked options must be exactly the chosen ones.
            if not self._clear_multiselect_search(field, position):
                return

            expected = set(chosen_texts)
            found = []
            endtime = time.time() + self.config.time_out
            matched = False

            while not matched and time.time() < endtime:
                state = read_state()
                if state is None:
                    return

                found = [option_text(option) for option in state['marked']]
                matched = set(found) == expected

                if not matched:
                    time.sleep(0.3)

            if not matched:
                self.log_error(f"Selection of multiselect '{field}' differs from the expected one. "
                               f"Expected: {sorted(expected)}. Found: {sorted(set(found))}.")
                return

        self._set_multiselect_list_visibility(field, position, opened=False)

    def _get_multiselect(self, field, position):
        """
        [Internal]

        Finds the displayed po-multiselect whose label matches the field. The DOM is read again on
        every call because the component is recreated by the framework after interactions.
        The label is compared by equal text first, then by text that starts with the field.

        :param field: Visible label of the multiselect.
        :type field: str
        :param position: Position of the multiselect when more than one has the same label.
        :type position: int

        :return: The matching element, or None when it was not found (the error is logged).
        :rtype: bs4.element.Tag or None

        Usage:

        >>> # Calling the method:
        >>> multiselect = self._get_multiselect('Filial', 1)
        """
        normalize = lambda text: str(text).strip().lower().rstrip('?*.: ')
        wanted = normalize(field)
        endtime = time.time() + self.config.time_out

        while time.time() < endtime:
            labeled = []
            for component in self.get_container_elements('po-multiselect', filter_displayeds=True):
                label = component.select_one('label.po-label')
                if label:
                    labeled.append((component, normalize(label.text)))

            matches = [component for component, text in labeled if text == wanted]
            if not matches:
                matches = [component for component, text in labeled if text.startswith(wanted)]

            if len(matches) >= position:
                return matches[position - 1]

            time.sleep(0.3)

        self.log_error(f"Couldn't find multiselect '{field}' at position {position}.")
        return None

    def _set_multiselect_list_visibility(self, field, position, opened):
        """
        [Internal]

        Opens or closes the options list of a multiselect by clicking on the field. The list is
        clicked once and then only observed, because a second click would revert the state.

        :param field: Visible label of the multiselect.
        :type field: str
        :param position: Position of the multiselect when more than one has the same label.
        :type position: int
        :param opened: True to open the list, False to close it.
        :type opened: bool

        :return: True when the list reached the requested state.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> self._set_multiselect_list_visibility('Filial', 1, opened=True)
        """
        clicked = False
        endtime = time.time() + self.config.time_out

        while time.time() < endtime:
            multiselect = self._get_multiselect(field, position)
            if multiselect is None:
                return False

            container = multiselect.select_one('div.po-multiselect-container')
            if (container is not None and not container.has_attr('hidden')) == opened:
                return True

            input_field = multiselect.select_one('div.po-multiselect-input')
            if input_field is not None and not clicked:
                try:
                    input_element = self.soup_to_selenium(input_field, twebview=True)
                    if self.click(input_element, click_type=enum.ClickType.SELENIUM) is False:
                        # Base.click scrolls the field to the top, which can leave it under the fixed header of the
                        # filter panel and make the click fail. So the field is centered and clicked here.
                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", input_element)
                        input_element.click()
                    # The flag is set only after a click that happened, so the next pass tries again otherwise.
                    clicked = True
                except Exception as error:
                    logger().debug(f"Field {field}: click not performed ({type(error).__name__}). Trying again")

            time.sleep(0.3)

        action = 'open' if opened else 'close'
        self.log_error(f"Couldn't {action} the options list of multiselect '{field}'.")
        return False

    def _clear_multiselect_search(self, field, position):
        """
        [Internal]

        Empties the search field of a multiselect whose options list is open.

        :param field: Visible label of the multiselect.
        :type field: str
        :param position: Position of the multiselect when more than one has the same label.
        :type position: int

        :return: True when the search field is empty.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> self._clear_multiselect_search('Filial', 1)
        """
        endtime = time.time() + self.config.time_out

        while time.time() < endtime:
            multiselect = self._get_multiselect(field, position)
            if multiselect is None:
                return False

            search_field = multiselect.select_one('input.po-listbox-search-input')
            if search_field is None:
                break

            search_element = self.soup_to_selenium(search_field, twebview=True)
            # The typed text lives in the element property, not in the DOM snapshot.
            if not search_element.get_attribute('value'):
                return True

            self.clear_input(search_element)
            time.sleep(0.3)

        self.log_error(f"Couldn't find the search field of multiselect '{field}'.")
        return False

    def poui_click(self, element, click_type=1):
        """
        POUI Click method
        :param element:
        :param click_type: ClickType enum. 1-3 types- **Default:** 1
        :type click_type: int
        :return:
        """

        self.switch_to_iframe()
        click_element = lambda: self.soup_to_selenium(element)

        self.scroll_to_element(click_element())
        self.wait_until_to(expected_condition="element_to_be_clickable", element=element, locator=By.XPATH)
        self.set_element_focus(click_element())
        self.wait_until_to(expected_condition="element_to_be_clickable", element=element, locator=By.XPATH)
        time.sleep(1)
        self.click(click_element(), click_type=enum.ClickType(click_type))

    def click_button(self, button, position=1, selector='po-button, po-dropdown', container=False):
        """
        [Internal]
        
        Clicks on a POUI button component.
        https://po-ui.io/documentation/po-button
        
        :param button: Button text/label to be clicked.
        :type button: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int
        :param selector: CSS selector for button component types. - **Default:** 'po-button, po-dropdown'
        :type selector: str
        :param container: Whether to search within a specific container. - **Default:** False
        :type container: bool
        
        :return: None
        :rtype: None
        """

        logger().info(f"Clicking on {button}")

        if (button.lower().strip() == "x"):
            self.set_button_x()
            return
        
        position -= 1
        element = None
        button_element = None
        clicktype = 1

        if not self.config.poui:
            self.twebview_context = True
                
        self.wait_element(term=button, optional_term=selector, scrap_type=enum.ScrapType.MIXED)
        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and not (element and button_element)):
            element = self.return_main_element(button, position, selector=selector, container=container)

            if not element:
                continue
            
            if element.name == 'po-button':
                button_element = next(iter(element.select('button')), None)

            elif element.name == 'po-dropdown':
                button_element = next(iter(element.select('div')), None)

            else:
                button_element = element

        if not element or not button_element:
            self.log_error("Couldn't find element")

        self.poui_click(button_element, clicktype)

    def ClickWidget(self, title, action, position, radio_input=False):
        """
        Clicks on the Widget or Widget action of POUI component.
        https://po-ui.io/documentation/po-widget

        :param tittle: Widget text title that you want to click.
        :param action: The name of action to be clicked
        :param position: Position which element is located. - **Default:** 1
        :param radio_input: If True, after finding the Widget (or its action) element, searches for the radio input
         (po-radio or input[type='radio']) inside it and clicks on it instead of the element itself.
         If there is more than one radio, the first one is used. - **Default:** False
        :type radio_input: bool

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickWidget(title='LEad Time SC x PC', action='Detalhes', position=1)
        >>> # Clicking on the radio input inside the Widget:
        >>> oHelper.ClickWidget(title='LEad Time SC x PC', radio_input=True)
        :return:
        """
        position -= 1
        element = None
        widget_found = False

        if not self.config.poui:
            self.twebview_context = True

        logger().info(f"Clicking on Widget")
        self.wait_element(term="po-widget")
        endtime = time.time() + self.config.time_out
        while (not element and time.time() < endtime):
            po_widget = self.web_scrap(term="po-widget", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                  main_container='body')

            if po_widget:
            
                if title:
                    po_widget = list(filter(lambda x: title.lower() in x.text.lower(), po_widget))

                if action:
                    po_widget = list(filter(lambda x: action.lower() in x.text.lower(), po_widget))

                if po_widget:
                    if len(po_widget) > position:
                        element = po_widget[position]

                        if action:
                            element = next(iter(list(filter(lambda x: action.lower() in x.text.lower(),
                                                            element.select("[class*='po-widget-action']")))), None)

                        if element and radio_input:
                            if not widget_found:
                                widget_found = True
                                logger().info("Searching for the radio input inside the Widget element")

                            element = next(iter(element.select("po-radio, input[type='radio']")), None)

                            if not element:
                                time.sleep(1)
                    else:
                        self.log_error("Couldn't find element")

        if not element:
            if radio_input and widget_found:
                self.log_error("Couldn't find radio input element in widget")
            else:
                self.log_error("Couldn't find element")

        self.poui_click(element)

    def TearDown(self):
        """
        Closes the webdriver and ends the test case.

        Usage:

        >>> #Calling the method
        >>> self.TearDown()
        """

        if self.config.new_log:
            self.execution_flow()

        if self.config.coverage:
            self.coverage()

        if self.config.num_exec:
            if not self.num_exec.post_exec(self.config.url_set_end_exec, 'ErrorSetFimExec'):
                self.restart_counter = 3
                self.log_error(f"WARNING: Couldn't possible send num_exec to server please check log.")

        try:
            self.driver.close()
        except Exception as e:
            logger().exception(f"Warning tearDown Close {str(e)}")

    def coverage(self):
        """
        [Internal]
        """
        # Put coverage data into file.
        data = self.driver.execute_script('return window.__coverage__')

        project_folder = list(data)[0].split('src')[0]

        folder_path = os.path.join(project_folder, ".nyc_output")

        self.create_folder(folder_path)

        file_name = f"out{str(time.time())}.json"
        file_path = os.path.join(folder_path, file_name)

        with open(file_path, 'w') as outfile:
            json.dump(data, outfile)

        # Generate HTML coverage report
        os.system("cd %s && %s report --reporter=lcov --reporter=text-summary" % (
            project_folder,
            os.path.join(project_folder, "node_modules", ".bin", "nyc")))
            
    def POSearch(self, content, placeholder):
        """
        Fill the POUI Search component.
        https://po-ui.io/documentation/po-page-dynamic-search

        :param content: Content to be Search.
        :type content: str
        :param placeholder: Placeholder of the search input, used to select it when there is more than one.
        :type placeholder: str
        :return: None

        Usage:

        >>> # Call the method:
        >>> oHelper.POSearch(content='Content to be Search')
        """
        element = None

        if not self.config.poui:
            self.twebview_context = True

        logger().info(f"Searching: {content}")
        self.wait_element(term='po-page')
        endtime = time.time() + self.config.time_out
        while (not element and time.time() < endtime):
            po_page = next(iter(self.web_scrap(term="[class='po-page']", scrap_type=enum.ScrapType.CSS_SELECTOR,
                               main_container='body')),None)
            if po_page:
                page_list = po_page.find_all_next('div', 'po-page-list-filter-wrapper')
                page_list = next(iter(list(filter(lambda x: self.element_is_displayed(x), page_list))),None)
                if page_list:
                    input = page_list.select('input')

                    if placeholder:
                        input = next(iter(list(filter(lambda x: x.attrs['placeholder'].lower() == placeholder.lower(), input))))
                    else:
                        input = next(iter(page_list.select('input')), None)

                    if input:
                        element = lambda: self.soup_to_selenium(input)

        if not element:
            self.log_error("Couldn't find element")
        
        self.switch_to_iframe()
        element().clear()
        element().send_keys(content)

        action = lambda: self.soup_to_selenium(next(iter(input.parent.select('po-icon'))))
        ActionChains(self.driver).move_to_element(action()).click().perform()


    def ClickTable(self, first_column=None, second_column=None, first_content=None, second_content=None, table_number=1, itens=False, click_cell=None,
                   checkbox=None, radio_input=None, columns=None, values=None, match_all=False, icon_class=None):
        """
            Clicks on the Table of POUI component.
            https://po-ui.io/documentation/po-table

            Supports both legacy and new syntax:

            **Legacy syntax (backward compatible):**
            >>> oHelper.ClickTable("Code", "", "000001", "", click_cell="Edit")
            >>> oHelper.ClickTable("Code", "Name", "000001", "John", click_cell="Edit")

            **New syntax (recommended):**

            >>> oHelper.ClickTable(columns='Code', values='000001', click_cell='Edit')
            >>> oHelper.ClickTable(columns=['Code', 'Name'], values=['000001', 'John'], click_cell='Edit')

            :param first_column: [LEGACY] First column name - **Default:** ""
            :type first_column: str
            :param second_column: [LEGACY] Second column name - **Default:** ""
            :type second_column: str
            :param first_content: [LEGACY] First column content - **Default:** ""
            :type first_content: str
            :param second_content: [LEGACY] Second column content - **Default:** ""
            :type second_content: str
            :param table_number: Grid position number when multiple grids exist - **Default:** 1
            :type table_number: int
            :param itens: [LEGACY] Click all items matching criteria - **Default:** False
            :type itens: bool
            :param click_cell: Column name to click - **Default:** ""
            :type click_cell: str
            :param checkbox: Click checkbox - **Default:** False
            :type checkbox: bool
            :param radio_input: Desired radio button state (True/False). Clicks until the informed state is reached - **Default:** None
            :type radio_input: bool
            :param columns: [NEW] List of column names or comma-separated string - **Default:** None
            :type columns: list or str
            :param values: [NEW] List of values or comma-separated string - **Default:** None
            :type values: list or str
            :param match_all: [NEW] If True, click in all matching rows - **Default:** False
            :type match_all: bool

            Usage:

            >>> # Legacy calls (still supported):
            >>> oHelper.ClickTable("Branch", "", "D MG 01", "", click_cell="Edit")
            >>> oHelper.ClickTable("Code", "Name", "000001", "John")
            >>> oHelper.ClickTable("Code", "", "000001", "", itens=True)

            >>> # New calls (recommended):
            >>> oHelper.ClickTable(columns='Branch', values='D MG 01', click_cell='Edit')
            >>> oHelper.ClickTable(columns=['Code', 'Name'], values=['000001', 'John'])
            >>> oHelper.ClickTable(columns='Status', values=True, match_all=True, checkbox=True)
            >>> self.oHelper_Poui.ClickTable(columns='Filial', values='D MG 01', radio_input=True)
            >>> self.oHelper_Poui.ClickTable(columns='Filial', values='D MG 01', radio_input=False)
            >>> # Click icon in row:
            >>> oHelper.ClickTable(columns='Code', values='000001', icon_class='arrow-up-right')
            >>> oHelper.ClickTable(columns='Code', values='000001', icon_class='ph-arrow-up-right')
            

            :return: None
            """
        element = None

        if not self.config.poui:
            self.twebview_context = True

        # Detect if using legacy syntax
        using_legacy = bool(first_column or second_column or first_content or second_content)
        using_new = bool(columns is not None or values is not None)

        # Cannot mix syntaxes
        if using_legacy and using_new:
            self.log_error(
                "Cannot mix legacy parameters (first_column, second_column, etc.) with new syntax (columns, values)")
            return

        # Convert legacy to new format
        if using_legacy:
            columns_list = []
            values_list = []
            if first_column and first_column.startswith('unnamed'):
                first_column = ''

            if first_column and first_content:
                columns_list.append(first_column)
                values_list.append(first_content)

            if second_column and second_content:
                columns_list.append(second_column)
                values_list.append(second_content)

            # Use itens parameter for legacy
            if itens:
                match_all = True

            logger().warning(
                "Deprecation: legacy parameters (first_column, second_column, first_content, second_content, itens)"
                " will be removed in a future version. Please use 'columns' and 'values'."
                " Applied conversion -> Columns: %s, Values: %s",
                columns_list, values_list)
        else:
            # Normalize new syntax to lists
            columns_list = self._normalize_to_list(columns)
            values_list = self._normalize_to_list(values)

        row_index_number = []
        count = 0
        column_index_number = None
        term = "[class='po-table'], po-table, kendo-grid"
        filter_info = dict(zip(columns_list, values_list)) if columns_list else {}
        logger().info(f"Clicking on Row with filters: {filter_info}")
        self.wait_element(term=term)

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and len(row_index_number) < 1 and count <= 3:

            try:
                table = self.return_table(selector=term, table_number=table_number)

                if table:
                    headers = self.get_headers_from_grids(table)
                    # Get column index if click_cell is specified
                    if click_cell:
                        try:
                            # Get the column index from headers
                            click_cell_lower = click_cell.lower().strip()
                            if headers and len(headers) > 0:
                                header_dict = headers[0]  # Get first (and usually only) header dict
                                if click_cell_lower in header_dict:
                                    column_index_number = header_dict[click_cell_lower]
                                else:
                                    logger().warning(f"Column '{click_cell}' not found for click_cell")
                        except (KeyError, IndexError) as e:
                            logger().warning(f"Error getting column index for '{click_cell}': {str(e)}")

                    # Build filter conditions
                    if columns_list and values_list:
                        if len(columns_list) != len(values_list):
                            self.log_error(f"Number of columns ({len(columns_list)}) must match number of values ({len(values_list)})")
                            return
                        row_index_number = self._find_row_by_content(table, columns_list, values_list, match_all)
                    else:
                        # No filters, select first row
                        row_index_number.append(0)

            except Exception as e:
                self.log_error(f"Content doesn't found on the screen! {str(e)}")

        if len(row_index_number) < 1:
            self.log_error(f"Content doesn't found on the screen with filters: {filter_info}")

        tr = table.select('tbody > tr')

        if hasattr(row_index_number, '__iter__'):
            for index in row_index_number:
                if checkbox is not None:
                    self.click_table_checkbox(table_number, row_index=index, checkbox_value=checkbox)
                elif radio_input:
                    row_radio_component = tr[index].select_one('po-radio, input[type="radio"]')
                    if row_radio_component:
                        logger().info(f"Clicking on radio button in row {index + 1}")
                        self.toggle_radio(row_radio_component, radio_input)
                    else:
                        self.log_error("Couldn't find radio button in the table row.")
                elif icon_class:
                    # Click on icon within the row
                    self._click_table_icon(tr[index], icon_class)
                else:
                    if column_index_number:
                        element_bs4 = tr[index].select('td')[column_index_number].select_one('span')

                    else:
                        element_bs4 = next(iter(tr[index].select('td')))
                        if click_cell is None:
                            clickable_spans = tr[index].select_one('td')
                            if clickable_spans:
                                icon = clickable_spans.select_one('.po-clickable')
                                if icon:
                                    element_bs4 = icon
                            else:
                                self.log_error("No clickable spans found in the table row.")
                    self.poui_click(element_bs4)
        else:
            index = row_index_number
            element_bs4 = next(iter(tr[index].select('td')))
            self.poui_click(element_bs4)


    def _click_table_icon(self, row_element, icon_class, column_index=None):
        """
        [Internal]
        Click on an icon within a table row based on class name.

        :param row_element: BeautifulSoup row element (tr)
        :param icon_class: Icon class name to search for (supports partial matching)
        :param column_index: Optional column index to restrict search
        :return: None
        """

        # Normalize icon class for searching (remove prefixes if needed)
        icon_class_normalized = icon_class.lower().strip()

        # Remove common prefixes to support flexible matching
        icon_class_patterns = [
            icon_class_normalized,
            f'an-{icon_class_normalized}'
        ]

        # If column_index is specified, search only in that column
        if column_index is not None:
            td_elements = row_element.select('td')
            if column_index < len(td_elements):
                cells = [td_elements[column_index]]
        else:
            cells = row_element.select('td')

        icon_element = None

        # Search for icon in cells
        for cell in cells:
            # Look for po-icon elements
            po_icons = cell.select('po-icon i, po-icon')

            for po_icon in po_icons:
                # Check if any of the class patterns match
                icon_classes = po_icon.get('class')
                icon_class_str = ' '.join(icon_classes).lower()

                # Check if any pattern matches in the icon classes
                for pattern in icon_class_patterns:
                    if pattern in icon_class_str or any(pattern in cls.lower() for cls in icon_classes):
                        icon_element = po_icon
                        break

                if icon_element:
                    break

            if icon_element:
                break

        # If not found in po-icon, try looking for direct icon classes
        if not icon_element:
            for cell in cells:
                for pattern in icon_class_patterns:
                    # Try to find by class attribute
                    potential_icons = cell.select(f'i.{pattern.replace("-", ".")}')
                    if potential_icons:
                        icon_element = potential_icons[0]
                        break

                if icon_element:
                    break

        if icon_element:
            logger().info(f"Clicking on icon with class '{icon_class}' in table row")
            # Click on the parent clickable element if it exists, otherwise click the icon itself
            clickable_parent = icon_element.find_parent(class_='po-clickable')
            if clickable_parent:
                self.poui_click(clickable_parent)
            else:
                # Try to find any clickable parent (div, span, etc.)
                potential_clickable = icon_element.find_parent(['po-icon'])
                if potential_clickable:
                    self.poui_click(potential_clickable)
                else:
                    self.poui_click(icon_element)
        else:
            self.log_error(f"Icon with class '{icon_class}' not found in table row")


    def _normalize_to_list(self, value) -> list:
        """
        [Internal]
        Normalize input to list format.

        :param value: Can be None, string (comma-separated), or list
        :return: List or empty list
        """
        if value is None:
            return []

        if isinstance(value, list):
            return value

        # Single value, convert to list
        return [str(value)]


    def _find_row_by_content(self, grid, columns, values, match_all=False, grid_number=0):
        """
        [Internal]
        Filter table rows based on column-value pairs and return matching indices.

        :param grid: BeautifulSoup grid to filter
        :param columns: List of column names
        :param values: List of values to match
        :param match_all: If True, return all matches. If False, return first match only
        :return: List of matching row indices
        """

        # Start with all rows as True

        col_indices_match = []
        matching_row_indices = []
        UNNAMED_COLUMN = 'unnamed'
        headers = self.get_headers_from_grids(grid)

        normalized_values = list(map(lambda x: x.lower().strip(), values))
        columns_numbers = []

        if columns:
            expected_columns = [x.lower().strip() for x in columns]
            expected_columns = ['' if x.startswith(UNNAMED_COLUMN) else x for x in expected_columns]
            difference = list(filter(lambda x: x not in list(headers[grid_number].keys()), expected_columns))
            columns_numbers = list(map(lambda x: headers[grid_number][x], expected_columns))

            if difference:
                logger().warning(f"Columns '{difference}' not found in table")
                return []

        grid_rows = grid.select('tbody tr')

        for row in grid_rows:
            row_columns = row.select('td')

            if len(row_columns) < len(columns) or not row_columns:
                self.log_error(f"There are not number of columns present in the grid")
                return []

            filtered_columns = [row_columns[x] for x in columns_numbers] if columns_numbers else row_columns
            if filtered_columns:
                filtered_cells = list(
                    filter(lambda x: x[1].text.lower().strip() == normalized_values[x[0]], enumerate(filtered_columns)))

                if len(filtered_cells) == len(normalized_values):
                    matching_row_indices.append(grid_rows.index(row))
                    if not match_all:
                        return matching_row_indices

        return matching_row_indices


    def _find_matching_column(self, grid_headers, column_name):
        """
        [Internal]
        Find column by name (case-insensitive, partial match).

        :param df: DataFrame
        :param column_name: Column name to search
        :return: Matched column name or None
        """
        normalized_search = column_name.lower().strip()
        if normalized_search in grid_headers:
            return grid_headers[normalized_search]
        return None


    def get_headers_from_grids(self, grids, column_name='', position=0):
        """
        [Internal]

        Returns a Dict with the headers and their indexes of each grid in *grids* parameter.

        :param grids: The grids to extract the headers.
        :type grids: List of BeautifulSoup objects

        :return: List of Dictionaries with each header value and index.
        :rtype: List of Dict

        Usage:

        >>> # Calling the method:
        >>> headers = self.get_headers_from_grids(grids)
        """

        headers = []
        labels = None
        index = []
        labels_list= []
        headers_term = "thead tr th"

        if isinstance(grids, list):
            for item in grids:
                labels = item.select(headers_term)
                if labels:
                    keys = list(map(lambda x: x.text.strip().lower(), labels))
                    labels_list.append(keys)
                    values = list(map(lambda x: x[0], enumerate(labels)))
                    headers.append(dict(zip(keys, values)))

        else:
            labels = grids.select(headers_term)
            if labels:
                keys = list(map(lambda x: x.text.strip().lower(), labels))
                labels_list.append(keys)
                values = list(map(lambda x: x[0], enumerate(labels)))
                headers.append(dict(zip(keys, values)))

        if column_name or column_name == '':
            duplicated_key = column_name.lower()
            duplicated_value = position-1 if position > 0 else 0

            for labels in labels_list:
                for idx, value in enumerate(labels):
                    if value == duplicated_key:
                        index.append(idx)
                if len(index) > 1:
                    for header in headers:
                        if duplicated_key in header:
                            header[duplicated_key] = index[duplicated_value]
                index = []

        return headers


    def toggle_radio(self, radio_element, active=True):
        '''Set input Radio from a tr Tag element (POUI or Kendo Grid)

        :param radio_element: BeautifulSoup4 element (po-radio or input[type="radio"])
        :param active: Boolean to set radio state (True=checked, False=unchecked)
        :return: None
        '''
        
        logger().debug("Toggling radio button to %s", "active" if active else "inactive")
        # Se é um input direto (Kendo Grid)
        if radio_element.name == 'input' and radio_element.get('type') == 'radio':
            radio_input = radio_element
            element_to_check = radio_element
        else:
            # Se é um po-radio (POUI) ou precisa buscar dentro
            radio_input = radio_element.select_one('input')
            element_to_check = radio_element

        if not radio_input:
            self.log_error("Couldn't find radio input element")
            return

        selenium_radio = self.soup_to_selenium(radio_input, twebview=True)

        radio_status = lambda: self.radio_is_active(element_to_check)
        success = lambda: radio_status() == active
        click_type = 2

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not success():
            self.click(selenium_radio, click_type=enum.ClickType(click_type))

            click_type += 1

            if click_type > 3:
                click_type = 1
        
        logger().debug("Radio button is now %s", "active" if radio_status() else "inactive")


    def radio_is_active(self, radio):
        '''Check if radio is active

        :param radio: BeautifulSoup4 (po-radio or input[type="radio"])
        :return: Boolean
        '''

        self.switch_to_iframe()

        # Se é um input direto (Kendo Grid)
        if radio.name == 'input' and radio.get('type') == 'radio':
            radio_td = radio.find_parent('td')
            if radio_td:
                # Usa Selenium para capturar o estado atualizado do DOM
                radio_td_selenium = self.soup_to_selenium(radio_td, twebview=True)
                radio_td_selected = radio_td_selenium.get_attribute('aria-selected') or ''
                return 'true' in radio_td_selected

        if radio.name == 'tr':
            return self.is_row_selected(radio)

        # Verifica se é po-radio (POUI) ou está dentro de um tr
        radio_tr = radio.find_parent('tr')
        if radio_tr:
            radio_selenium = self.soup_to_selenium(radio_tr, twebview=True)
            radio_class = radio_selenium.get_attribute('class') or ''
            return 'active' in radio_class or 'k-selected' in radio_class

        radio_input = next(iter(radio.select('input')), None)
        if radio and radio.name == 'po-radio' and radio_input:
            selenium_input = self.soup_to_selenium(radio_input, twebview=True)
            return selenium_input.get_property('checked')

        return False


    def is_row_selected(self, row_element):
        '''Check if a table row is selected (for both POUI and Kendo Grid)

        :param row_element: BeautifulSoup4 element of the table row (tr)
        :return: Boolean indicating if the row is selected
        '''

        self.switch_to_iframe()

        row_selenium = self.soup_to_selenium(row_element, twebview=True)
        row_class = row_selenium.get_attribute('class') or ''
        return 'selected' in row_class or 'k-selected' in row_class or row_element.get('aria-selected', '').lower() == 'true'


    def click_table_checkbox(self, table_position, row_index, checkbox_value=True, checkbox_position=1):

        checkbox_position -= 1
        is_checked = False
        table_checkbox_term = "po-checkbox, kendo-checkbox"

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not is_checked:
            table = self.return_table(selector=self.grid_selectors["grid_containers"], table_number=table_position)
            tr = table.select('tbody > tr')
            columns = tr[row_index].select('td')
            checkbox_columns = [col for col in columns if col.select_one(table_checkbox_term)]
            if len(checkbox_columns) > checkbox_position:
                checkbox = checkbox_columns[checkbox_position].select_one(table_checkbox_term)
                if checkbox:
                    is_checked = self.checkbox_is_checked(checkbox)
                    check_icon = checkbox.select_one('span, input')

                    # Click only if current state is different from desired state
                    if check_icon and is_checked != checkbox_value:
                        logger().debug(f"Clicking checkbox at row {row_index + 1}.")
                        self.poui_click(check_icon)
                        time.sleep(1)

    @count_time
    def _clear_table_selection(self, table_number=1, selection_type='all'):
        """
        Remove selection from all selected rows in THF/Kendo grids.

        Supports row selection controlled by checkbox or radio input inside
        the grid selection column.

        :param table_number: Grid position when multiple grids exist on screen. - **Default:** 1
        :type table_number: int
        :param selection_type: Selection type to clear. Available values: 'checkbox', 'radio', 'all'. - **Default:** 'all'
        :type selection_type: str

        :return: True if selection was cleared before timeout, otherwise False.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper._clear_table_selection()
        >>> oHelper._clear_table_selection(table_number=2)
        >>> oHelper._clear_table_selection(selection_type='radio')
        >>> oHelper._clear_table_selection(selection_type='checkbox')
        """

        selection_type = str(selection_type).strip().lower()
        valid_selection_types = ['checkbox', 'radio', 'all']
        if selection_type not in valid_selection_types:
            self.log_error(
                f"Invalid selection_type '{selection_type}'. Use one of: {valid_selection_types}")
            return False

        logger().info(
            f"Clearing selected rows from table {table_number} using selection_type '{selection_type}'")

        selector = self.grid_selectors["grid_containers"]

        table = self.return_table(selector=selector, table_number=table_number)
        if not table:
            logger().debug(f"Table {table_number} was not found.")
            return False

        rows = table.select('tbody > tr')
        if not rows:
            logger().debug(f"Table {table_number} has no rows.")
            return True

        # Busca direta na tabela para reduzir iterações e custo de parsing.
        checkbox_component = bool(
            table.select_one('tbody td po-checkbox, tbody td kendo-checkbox, tbody td input[type="checkbox"]')
        )
        radio_component = bool(
            table.select_one('tbody td po-radio, tbody td input[type="radio"]')
        )

        if not checkbox_component and not radio_component:
            logger().debug(
                f"No checkbox or radio components found in table {table_number}. Cannot clear selection.")
            return True

        
        selected_row_indices = [idx for idx, row in enumerate(rows) if self.is_row_selected(row)]

        if not selected_row_indices:
            logger().debug("No selected rows found in table.")
            return True

        checkbox_selectors = 'po-checkbox, kendo-checkbox, input[type="checkbox"]'
        radio_selectors = 'po-radio, input[type="radio"]'
        allow_checkbox = selection_type in ['checkbox', 'all'] and checkbox_component
        allow_radio = selection_type in ['radio', 'all'] and radio_component
        handled_count = 0

        # Itera sobre as linhas selecionadas e tenta desmarcar usando o tipo de seleção identificado
        for row_index in selected_row_indices:

            row = rows[row_index]

            row_handled = False
            row_checkbox = row.select_one(checkbox_selectors) if allow_checkbox else None
            row_radio = row.select_one(radio_selectors) if allow_radio else None

            if row_checkbox:
                self.click_table_checkbox(table_number, row_index=row_index, checkbox_value=False)
                row_handled = True
            elif row_radio:
                self.toggle_radio(row_radio, active=False)
                row_handled = True
            elif selection_type == 'all':
                selection_click_target = next(iter(row.select('td')), None)
                if selection_click_target:
                    self.poui_click(selection_click_target)
                    row_handled = True
                else:
                    logger().debug(f"No selectable cell found in selected row {row_index + 1}.")
            elif selection_type == 'radio' and allow_radio:
                logger().debug(f"No radio input found in selected row {row_index + 1}.")
            elif selection_type == 'checkbox' and allow_checkbox:
                logger().debug(f"No checkbox found in selected row {row_index + 1}.")

            if row_handled:
                handled_count += 1

        if handled_count < 1:
            logger().debug(
                f"No selected rows matched selection_type '{selection_type}'.")
            return True


    def checkbox_is_checked(self, checkbox_element):
        """
        Verifica se o checkbox está marcado em componentes POUI ou Kendo Grid.

        :param checkbox_element: Elemento BeautifulSoup4 do checkbox
        :type checkbox_element: bs4.element.Tag
        :return: True se o checkbox estiver marcado, False caso contrário
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> is_checked = self.checkbox_is_checked(checkbox_element)
        """

        # Verifica se é um po-checkbox (POUI)
        span = checkbox_element.select_one('span')
        if span:
            span_sl = self.soup_to_selenium(span, twebview=True)
            if span_sl.get_attribute('aria-checked') is not None:
                return 'true' in span_sl.get_attribute('aria-checked')

        # Verifica pela célula da tabela (Kendo Grid)
        td_cell = checkbox_element.find_parent('td')
        if td_cell:
            td_cell_sl = self.soup_to_selenium(td_cell, twebview=True)
            if td_cell_sl.get_attribute('aria-selected') is not None:
                return 'true' in td_cell_sl.get_attribute('aria-selected')

        return None


    def return_table(self, selector, table_number):

        table_number -= 1 if table_number > 0 else 0

        self._po_loading()
        tables = []

        logger().debug(f"Locating tables with selector '{selector}' for table number {table_number + 1}")
        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not tables:
            tables = self.get_container_elements(selector, filter_displayeds=True)
            time.sleep(0.1)

        if tables:
            if len(tables) - 1 >= table_number:
                self.scroll_to_element(self.soup_to_selenium(tables[table_number], twebview=True))
                return tables[table_number]
            logger().debug(
                f"Requested table number {table_number + 1} out of range. Total tables found: {len(tables)}"
            )
            return []
        if not tables:
            logger().debug(f"No tables found with selector '{selector}'")
            return tables


    def data_frame(self, object):
        '''Return a DataFrame from a Beautiful Soup Table

        :param object: BeautifulSoup4 Table
        :return: Pandas dataframe
        '''

        df = (next(iter(pd.read_html(str(object)))))

        converters = {c: lambda x: str(x) for c in df.columns}

        df = (next(iter(pd.read_html(str(object), converters=converters)), None))

        if not df.empty:
            return df.fillna('Not Value')


    def POTabs(self, label):
        """
        Clicks on a Label in po-tab.
        https://po-ui.io/documentation/po-tabs

        :param label: The tab label name
        :type label: str

        >>> # Call the method:
        >>> oHelper.POTabs(label='Test')
        :return: None
        """

        self.wait_element(term="[class='po-tabs-container']", scrap_type=enum.ScrapType.CSS_SELECTOR)

        po_tab_button = self.web_scrap(term="po-tab-button", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                       main_container='body')

        label_element = next(
            iter(list(filter(lambda x: x.text.lower().strip() == label.lower().strip(), po_tab_button))))

        element = next(iter(label_element.select('div')))

        self.poui_click(element)

    def click_icon(self, label, class_name, position):
        """
        [Internal]
        
        Click on the POUI Icon by label, class_name or both.
        https://po-ui.io/guides/icons

        :param label: The tooltip name for icon. If empty, only class_name is used for filtering. - **Default:** ""
        :type label: str
        :param class_name: The POUI class name for icon. Can be single class or space-separated classes.
        :type class_name: str
        :param position: Position of the icon element when multiple matches exist. - **Default:** 1
        :type position: int
        :return: None

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickIcon(label='Delete')
        >>> oHelper.ClickIcon(class_name='po-icon po-icon-delete')
        >>> oHelper.ClickIcon(label='Delete', class_name='po-icon po-icon-delete')
        """

        position -= 1
        element = None

        term = 'po-icon'

        if class_name:
            term += ' i.' + '.'.join(class_name.split(' '))

        self.wait_element(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR)

        logger().info(f"Clicking on Icon: {label or class_name}")

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not element:

            po_icon = self.get_container_elements(term, filter_displayeds=True)

            if po_icon:
                if label:
                    po_icon = self.filter_by_tooltip_value(po_icon, label)

                if po_icon:
                    element = po_icon[position]
                    self.poui_click(element)

        if not element:
            self.log_error(f"Element '{label or class_name}' doesn't found!")

    def return_icon_class(self, class_name, elements, position):
        """

        :param class_name: The POUI class name for icon
        :type class_name: str
        :param elements: bs4 element
        :type elements: object
        :return: filtered bs4 object
        """

        icon_classes = list(filter(lambda x: 
            class_name.lower().strip() in ' '.join(x.get('class', [])),
                                     elements))
        if icon_classes:
            return icon_classes[position]

    def click_avatar(self, position):
        """
        Click on the POUI Profile Avatar icon.
        https://po-ui.io/guides/Avatar

        :param position: - **Default:** 1
        :type position: int

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickAvatar(position=1)
        >>> oHelper.ClickAvatar()
        """

        logger().info("Clicking on Avatar profile")
        position = position-1 if position > 0 else 0
        element = None
        term = 'po-avatar'

        self.wait_element(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR)

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not element:
            po_avatar = self.web_scrap(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                     main_container='body')

            if po_avatar:
                po_avatar_filtered = list(filter(lambda x: self.element_is_displayed(x), po_avatar))

                if po_avatar_filtered:
                    if len(po_avatar_filtered) > position:
                        element = po_avatar_filtered[position]

                        self.poui_click(element)

        if not element:
            self.log_error(f"Element '{element}' doesn't found!")

    def click_popup(self, label):
        """Click on the POUI Profile Avatar icon.
        https://po-ui.io/documentation/po-popup

        :param label:
        :type label: str

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickPopup(label="Popup Item")
        >>> oHelper.ClickPopup()
        """
        logger().info(f"Clicking on Popup: {label}")

        element = None
        term = 'po-item-list'
        label = label.lower().strip()

        self.wait_element(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR)

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not element:
            po_list_item = self.get_container_elements(term, filter_displayeds=True)
            if po_list_item:
                po_item = list(filter(lambda x: x.text.lower().strip() == label, po_list_item))
                element = next(iter(po_item), None)

                if element:
                    self.poui_click(element)


    def click_checkbox(self, label):
        """Click on the POUI Checkbox.
        https://po-ui.io/documentation/po-checkbox

        :param label:
        :type label: str

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickCheckBox(label="CheckBox label")
        """

        label = label.strip().lower()
        term = 'po-checkbox'
        container_element = None
        self.wait_element(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR)

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not container_element:
            po_checkbox_itens = self.web_scrap(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body')
            if po_checkbox_itens:
                checkbox_filtered = list(filter(lambda x: x.text.lower().strip() == label, po_checkbox_itens))

                if checkbox_filtered:
                    po_element = next(iter(checkbox_filtered), None)
                    container_element = next(iter(po_element.select('.container-po-checkbox')),None)
                    if container_element:
                        self.poui_click(container_element)

        if not container_element:
            self.log_error(f"CheckBox '{label}' doesn't found!")


    def click_combo(self, field, value='', position=1, second_value='', match_case=True):
        '''Select a value for list combo inputs.

        :param field: label of field
        :type field: str
        :param value: value to input on field
        :type value: str
        :param position: position passed to the label lookup. - **Default:** 1
        :type position: int
        :param second_value: value below the principal value (after the ":"). Not every combo has it. When it is
            informed without ``value``, the selection is not validated, because the field receives the principal
            value of the item, which is unknown in that case.
        :type second_value: str
        :param match_case: If True, requires exact normalized match; if False, allows partial normalized match.
            The same rule is used to select the item and to check the value shown in the field after the selection.
        :type match_case: bool
        :return: None
        '''

        success = None
        position -= 1
        current_value = None

        logger().info(f"Clicking on {field}")
        self.wait_element(term='po-combo')

        endtime = time.time() + self.config.time_out
        while (not success and time.time() < endtime):
            po_combo_list = self.web_scrap(term='po-combo', scrap_type=enum.ScrapType.CSS_SELECTOR,
                                            position=position, main_container='body')
            po_combo_displayeds = list(filter(lambda x: self.element_is_displayed(x), po_combo_list))
            if po_combo_displayeds:
                po_combo_filtred = next(iter(filter(lambda x: self.filter_label_element(field.strip(), x, position + 1),
                                                    po_combo_displayeds)),None)
                po_input = po_combo_filtred.find_next('input')
                if po_input:
                    po_input_sel = self.soup_to_selenium(po_input, twebview=True)
                    match_mode = 1 if match_case else 2

                    self.open_input_combo(po_combo_filtred)
                    self.send_keys(po_input_sel, value if value else second_value)
                    self.click_po_list_box(value, second_value, match_mode=match_mode)
                    current_value = self.get_web_value(self.soup_to_selenium(po_input, twebview=True))
                    # The input must show the requested option, compared with the same match mode used to select it.
                    # second_value alone is not validated because the input receives the principal value, which is unknown then.
                    success = self._match_po_item_value(value, current_value, match_mode) if value else True
                    if not success:
                        logger().debug(f"ClickCombo: field '{field}' shows '{current_value}', expected '{value}' (match mode {match_mode}).")

        if not success:
            self.log_error(f'Click on {value} of {field} Fail. Please Check')

    def click_po_list_box(self, value="", second_value="", program_call=False, match_mode=1) -> None:
        '''
        :param value: Value to select on po-list-box
        :type value: str
        :param second_value: value below the principal value (after the ":")
        :type second_value: str
        :param program_call: If True, clears the routine attributes of the config when the item is not found
        :type program_call: bool
        :param match_mode: Matching strategy used to find the item. 1 = exact match, 2 = contains, 3 = program code match.
        :type match_mode: int
        :return: None
        '''
        orig_value = value
        orig_second_value = second_value
        value = str(value or '').strip().lower()
        second_value = str(second_value or '').strip().lower()

        po_item_list = self._get_po_item_list(value, second_value, match_mode=match_mode)

        if not po_item_list:
            message = f"Item list '{orig_value or orig_second_value}' not found"
            if program_call:
                self.config.routine_type = ''
                self.config.routine = ''
            if self.log.get_testcase_stack() == 'setUpClass':
                self.restart_counter = 3
            self.log_error(message)

        po_item_list_div = po_item_list.find_next('div')
        self.scroll_to_element(self.soup_to_selenium(po_item_list_div, twebview=True))
        self.click(self.soup_to_selenium(po_item_list_div, twebview=True))
            

    def _get_po_item_list(self, value="", second_value="", match_mode=1) -> Tag:
        """
        [Internal]
        
        Finds and returns a specific item from a POUI list box based on the provided parameters.
        
        :param value: Primary value to search for (label). - **Default:** ""
        :type value: str
        :param second_value: Secondary value to search for (value field). - **Default:** ""
        :type second_value: str
        :param match_mode: Matching strategy used to find the item. 1 = exact match, 2 = contains, 3 = program code match. - **Default:** 1
        :type match_mode: int
        :return: The BeautifulSoup Tag object of the matching list item, or None if not found
        :rtype: Tag or None
        """
        try:
            self.wait_element(term='po-listbox')
            po_items_list = self.web_scrap(term='po-item-list', scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body')
            return next(iter(list(filter(lambda x: self.find_po_item_list(x, value, second_value, match_mode=match_mode), po_items_list))), None)
        
        except Exception as e:
            return None

    def _match_po_item_value(self, expected, current, match_mode=1):
        """
        [Internal]

        Compare expected and current PO item values using the chosen match mode.
        """
        expected = str(expected or '').strip().lower()
        current = str(current or '').strip().lower()
        match_mode = match_mode if match_mode in [1, 2, 3] else 1

        if match_mode == 2:
            return expected in current

        if match_mode == 3:
            expected_program = expected.split('-', 1)[0].strip()
            current_program = current.split('-', 1)[0].strip()
            return expected_program == current_program

        return expected == current
    
    def find_po_item_list(self, po_item_list, param_label, param_value, match_mode=1):
        '''This method is used to filter the po-item-list elements based on the label and value match.


        :param list_elements: list of BeautifulSoup po-item-list elements
        :type list_elements: list
        :param label_text:
        :param value_text:
        :param attr: attribute to be checked in the po-item-list
        :return: Filtered BeautifulSoup element or None if not found
        '''

        item_list_data = self._get_item_list_data(po_item_list)

        elem_label = item_list_data.get('label')
        elem_value = item_list_data.get('value')

        compare_label = lambda expected, current: self._match_po_item_value(expected, current, 1 if match_mode == 3 else match_mode)
        compare_value = lambda expected, current: self._match_po_item_value(expected, current, match_mode)

        if param_label and param_value:
            return compare_label(param_label, elem_label) and compare_value(param_value, elem_value)

        elif param_label and not param_value:
            return compare_label(param_label, elem_label)

        elif not param_label and param_value:
            return compare_value(param_value, elem_value)

    def _get_item_list_data(self, po_item_list) -> dict:
        """
        [Internal]
        
        Extracts and normalizes data from a POUI item list element.
        
        :param po_item_list: BeautifulSoup element representing a po-item-list
        :type po_item_list: bs4.element.Tag
        :return: Normalized dictionary with item list data
        :rtype: dict
        """
        element_data_str = po_item_list.get(f'data-item-list')
        atr_value_dict = self.string_to_json(element_data_str)
        return self.normalize_json(atr_value_dict)

    def normalize_json(self, json, lower_case=True):
        if lower_case:
            return {str(k).strip().lower(): self.normalize_json(v) if isinstance(v, dict) else str(v).strip().lower() for k, v in json.items()}
        else:
            return {str(k).strip(): self.normalize_json(v) if isinstance(v, dict) else str(v).strip() for k, v in json.items()}

    def string_to_json(self, string):
        '''Convert a string to a json object

        :param string: String to be converted
        :type string: str
        :return: json object
        '''
        try:
            return json.loads(string)
        except json.JSONDecodeError as e:
            logger().debug(f"Error decoding JSON data: {e}")
            return None


    def open_input_combo(self, po_combo):
        '''
        :param po_combo: po-combo object
        :type: Bs4 object
        :return:
        '''

        combo_container = next(iter(po_combo.select('.po-combo-container')),None)
        combo_input = next(iter(po_combo.select('input')), None)

        if combo_container:
            closed_combo = lambda: self.soup_to_selenium(combo_container, twebview=True).get_attribute('hidden')
            endtime = time.time() + self.config.time_out
            while (closed_combo() and time.time() < endtime):
                self.click(self.soup_to_selenium(combo_input, twebview=True))
                
    def click_look_up(self, label=None, search_value=None):
        """Use to click and search value in Lookup components

        https://po-ui.io/documentation/po-lookup
        :param label: field from lookup input
        :type: str
        :param search_value: Value to input in search field
        :type: str
        :return:
        """

        try:
            self.wait_element(term='po-lookup', scrap_type=enum.ScrapType.CSS_SELECTOR)
            lookup_filtered = []

            lookup_components = self.web_scrap(term="po-lookup", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body', check_help=False)
            if lookup_components is not None:
                if label:
                    #filter lookup by label match
                    lookup_filtered = list(filter(lambda x: hasattr(x, 'label') and label.lower().strip() in x.text.lower().strip() ,lookup_components))
                    lookup_filtered = next(iter(lookup_filtered), None)

            if lookup_filtered:
                # find search po-icon component in lookup window
                search_icon = lookup_filtered.select_one('po-icon')
                if search_icon:
                    selenium_icon = self.wait_soup_to_selenium(search_icon, twebview=True, element='po-icon')
                    self.scroll_to_element(selenium_icon)
                    self.set_element_focus(selenium_icon)
                    self.click(selenium_icon)

                    logger().info(f"Search icon for the '{label}' field clicked successfully.")

                    # Wait table show up
                    self.wait_element_timeout(term=".po-table-row", scrap_type=enum.ScrapType.CSS_SELECTOR, timeout=10,
                                              main_container='body')

                    if search_value:
                        # Scrap lookup filter component
                        search_field = next(iter(self.web_scrap(term=".po-lookup-filter-content",
                                                      scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body')), None)
                        if search_field:
                            search_input_field = search_field.select_one('.po-input')
                            if search_input_field:
                                # Click on component and send search_value keys
                                self.switch_to_iframe()
                                selenium_input_field = self.wait_soup_to_selenium(search_input_field, twebview=True, element='.po-input')
                                self.set_element_focus(selenium_input_field)
                                self.click(selenium_input_field, click_type=enum.ClickType.SELENIUM)
                                self.send_keys(selenium_input_field, search_value)

                                # Click on search icon to filter inputed value
                                po_search_icon = search_field.select_one('po-icon')
                                selenium_search_icon = self.wait_soup_to_selenium(po_search_icon, twebview=True, element='po-icon')
                                self.click(selenium_search_icon, click_type=enum.ClickType.SELENIUM)

                        if not search_field:
                            self.log_error(f"Field '{search_value}' not found.")
                else:
                    self.log_error(f"Search icon for the '{label}' field not found in the DOM.")
            else:
                self.log_error(f"Lookup to {label} component not found in the DOM.")
        except Exception as e:
            self.log_error(f"Error clicking the search icon for the '{label}' field: {e}")

    def wait_soup_to_selenium(self, soup_object, twebview=False, timeout=60, element: str = ''):

        success = False
        endtime = time.time() + timeout
        while (not success and time.time() < endtime):
            success = self.soup_to_selenium(soup_object=soup_object, twebview=twebview)

        if time.time() > endtime:
            logger().debug(f'SOUP:{element} to Selenium element not found')

        return success
    
    def _click_link(self, text='', href='', position=1, contains=False) -> None:

        logger().info(f"Clicking on Link: {text or href}")

        if not text and not href:
            self.log_error("No search parameters were passed (text and href).")
        
        term = "po-link"
        text = text.strip().lower() if text else ''
        href = href.strip().lower() if href else ''
        position -= 1
        success = False
        links = []
        links_filtered = []

        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and not success):

            links = self.web_scrap(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR, twebview=True, main_container='body')
            links = list(filter(lambda x: self.element_is_displayed(x), links))

            if text:
                if contains:
                    links_filtered = list(filter(lambda x: text in x.text.strip().lower(), links))
                else:
                    links_filtered = list(filter(lambda x: text == x.text.strip().lower(), links))

            if href:
                # if text filter was applied, filter again based on href
                if text:
                    links = links_filtered

                links_filtered = list(filter(lambda x: x.select_one('a') and x.select_one('a').get('href'), links))

                if contains:
                    links_filtered = list(filter(lambda x: href in x.select_one('a').get('href').strip().lower(), links_filtered))
                else:
                    links_filtered = list(filter(lambda x: href == x.select_one('a').get('href').strip().lower(), links_filtered))

            if links_filtered and 0 <= position < len(links_filtered):
                link = links_filtered[position]

                if link.name == 'po-link':
                    link = link.find(True, recursive=False)

                if link:
                    link = self.soup_to_selenium(link)
                    success = self.send_action(action=self.click, element=lambda: link, twebview=True)

        if not success:
            self.log_error(f"Couldn't find link: {text or href}")

    def send_action(self, action=None, element=None, value=None, right_click=False, click_type=None, wait_change=True, twebview=None):
        """

        Sends an action to element and compare it object state change.

        :param action: selenium function as a reference like click, actionchains or send_keys.
        :param element: selenium element as a reference
        :param value: send keys value
        :param right_click: True if you want a right click
        :param click_type: ClickType enum. 1-3 types- **Default:** None
        :type click_type: int
        :return: True if there was a change in the object
        """

        if twebview == None:
            twebview = True if self.config.poui_login else False

        soup_before_event = self.get_current_DOM(twebview=twebview)
        soup_after_event = soup_before_event

        soup_select = None

        main_click_type = click_type

        click_type = 1 if not main_click_type else click_type

        endtime = time.time() + self.config.time_out
        try:
            while ((time.time() < endtime) and (soup_before_event == soup_after_event)):
                logger().debug(f"Trying to send action")
                if right_click:
                    soup_select = self.get_soup_select(".tmenupopupitem, wa-menu-popup-item")
                    if not soup_select:
                        action(element(), right_click=right_click)
                elif value:
                    action(element(), value)
                elif element:
                    self.set_element_focus(element(), twebview=twebview)
                    action(click_type=enum.ClickType(click_type), element=element())
                elif action:
                    action()
                    
                time.sleep(1)

                if soup_select:
                    soup_after_event = soup_select
                elif soup_select == []:
                    soup_after_event = soup_before_event
                else:
                    soup_after_event = self.get_current_DOM(twebview=twebview)

                click_type = click_type+1 if not main_click_type else click_type

                if click_type > 3:
                    click_type = 1

                if not wait_change:
                    return True

        except Exception as e:
            if self.config.smart_test or self.config.debug_log:
                logger().debug(f"Warning Exception send_action {str(e)}")
            return False

        if self.config.smart_test or self.config.debug_log:
            logger().debug(f"send_action method result = {soup_before_event != soup_after_event}")
        return soup_before_event != soup_after_event

    def get_soup_select(self, selector):
        """
        Get a soup select object.

        :param selector: Css selector
        :return: Return a soup select object
        """

        twebview = True if self.config.poui_login else False

        soup = self.get_current_DOM(twebview=twebview)

        return soup.select(selector)


    def click_switch(self, label='', value=True , position=1):
        """

        Click on POUI Switch component
        https://po-ui.io/documentation/po-switch

        :param label: field from lookup input
        :type: str
        :param value: Desired value of the Switch component. - **Default:** True
        :type value: bool
        :param position: Position which duplicated element is located. - **Default:** 1
        :type position: int

        """

        logger().info(f"Clicking on Switch: {label}")

        switch_term = 'po-switch'
        label = label.strip().lower()
        success = False
        switch_bs_component = []

        self.wait_element(term=switch_term)

        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and not success):

            if not switch_bs_component:
                switch_bs_component = self.search_element_position(label, position,
                                                                   input_selector=switch_term, direction=False)

            if switch_bs_component:
                toggle_container = switch_bs_component.select_one('.po-switch-container')
                switch_element = lambda: self.soup_to_selenium(toggle_container or switch_bs_component, twebview=True)

                if self.get_switch_value(switch_bs_component) != value:
                    self.click(switch_element(), click_type=enum.ClickType.SELENIUM)
                else:
                    success = True

        if not success:
            self.log_error(f"Couldn't find element {label}")


    def get_switch_value(self, switch_component):
        """

        Get the current value of a POUI Switch component
        https://po-ui.io/documentation/po-switch

        :param switch_component: BeautifulSoup object representing the switch component
        :type switch_component: BeautifulSoup object
        :return: Current value of the switch (True/False)
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> switch_value = self.get_switch_value(switch_component)
        """
        switch_container = switch_component.select_one('.po-switch-container')
        if switch_container:
            switch_status = self.soup_to_selenium(switch_container, twebview=True).get_attribute('aria-checked')
            return switch_status.lower() == 'true'
        return None

    def get_current_container(self):
        """
        [Internal]

        An internal method designed to get the current container.
        Returns the BeautifulSoup object that represents this container or NONE if nothing is found.

        :return: The container object
        :rtype: BeautifulSoup object

        Usage:

        >>> # Calling the method:
        >>> container = self.get_current_container()
        """
        soup = self.get_current_DOM(twebview=True)
        containers = soup.select(self.containers_selectors["GetCurrentContainer"])
        displayeds_containers = list(filter(lambda x: self.element_is_displayed(x), containers))
        sorted_containers = self.zindex_sort(displayeds_containers, True)
        return next(iter(sorted_containers), None)
    
    def get_container_elements(self, selector: str, select_all: bool = True, filter_displayeds: bool = False):
        """
        [Internal]

        Gets element(s) from the current container using a CSS selector.

        :param selector: CSS selector used to find elements inside the current container.
        :type selector: str
        :param select_all: If True, returns all matched elements as a list. If False, returns only the first matched element.
        :type select_all: bool
        :param filter_displayeds: If True, filters results keeping only displayed elements.
        :type filter_displayeds: bool

        :return: Returns a list of BeautifulSoup elements when `select_all=True`; returns a single BeautifulSoup element
                 when `select_all=False`; returns `None` when `select_all=False` and no element is found.
        :rtype: list[bs4.element.Tag] or bs4.element.Tag or None

        Usage:

        >>> # Return all elements (list)
        >>> elements = self.get_container_elements('po-button')
        >>> # Return first element only
        >>> element = self.get_container_elements('po-button', select_all=False)
        >>> # Return displayed elements only
        >>> displayed_elements = self.get_container_elements('po-button', filter_displayeds=True)
        """
        container = self.get_current_container()

        if container is None:
            return [] if select_all else None

        elements = container.select(selector)

        if filter_displayeds:
            elements = list(filter(lambda x: self.element_is_displayed(x), elements))

        return elements if select_all else next(iter(elements), None)

    def execute_js_selector(self, term, objects, get_all=True, shadow_root=True):
            """
            Execute a javascript selector in a selenium object and return the element or elements found
            :param term: Css selector
            :param objects: Selenium object
            :param get_all: True if you want all elements found or False if you want only the first element found
            :param shadow_root: True if the element is in a shadow root 
            :return: Selenium object or list of selenium objects
            """

            elements = None
            selector_prefix = "arguments[0].shadowRoot." if shadow_root else "arguments[0]."

            if get_all:
                script = f"return {selector_prefix}querySelectorAll('{term}')"
            else:
                script = f"return {selector_prefix}querySelector('{term}')"

            try:
                elements = self.driver.execute_script(script, objects)
            except:
                pass

            return elements if elements else None
    
    def _get_program_by_desc(self, program_desc: str = "") -> str:
        """
        [Internal]
        
        Retrieves the program code/value from a POUI item list by searching for its description.
        
        :param program_desc: Program description to search for. - **Default:** ""
        :type program_desc: str
        :return: The program code in uppercase
        :rtype: str
        """
        program_desc = program_desc.strip().lower()

        po_item_list = self._get_po_item_list(value=program_desc)
        if not po_item_list: 
            message = f"Item list '{program_desc}' not found!"
            self.config.routine_type = ''
            self.config.routine = ''
            if self.log.get_testcase_stack() == 'setUpClass':
                self.restart_counter = 3
            self.log_error(message)
        item_list_data = self._get_item_list_data(po_item_list)
        return item_list_data.get('value').split('-')[0].strip().upper()
    
    def set_log_info_config(self):
        """
        [Internal]
        """

        if self.config.release:
            self.log.release = self.config.release
            self.log.version = self.config.release.split('.')[0]

        if self.config.top_database:
            self.log.database = self.config.top_database

        if self.config.build_version:
            self.log.build_version = self.config.build_version

        if self.config.lib_version:
            self.log.lib_version = self.config.lib_version

    def log_error_newlog(self):
        self.log_error('Please check config.json key "Release".It is necessary to generate the log on the dashboard. ex: "Release": "12.1.2310" ')


    def escape_to_main_menu(self):
        """[Internal]

        Tries to navigate back to the main menu screen and waits until the menu is visible.

        Two strategies are combined on each attempt, both preserved for backward compatibility:

        1. Sending the ESC key (legacy behavior).
        2. Clicking the close (x) button of the current screen, needed since POUI
           changed the behavior and some routines no longer close with ESC.

        Any open dialog (warning, coin or news) found in between is closed.

        :return: None
        """

        term = "[class*='card-wrapper']"

        success = self.wait_element_timeout(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR, 
                                            timeout=10, main_container="body", twebview=True)

        endtime = time.time() + self.config.time_out /2
        while time.time() < endtime and not success:
            logger().info('Escape to menu')
            ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()

            if any([self.check_warning_screen(), self.check_coin_screen(), self.check_news_screen()]):
                logger().info('Found layers after Escape to menu')
                self.close_screen_before_menu()

            success = self.check_tmenu_screen()

            if not success and self.click_close_button_to_menu():
                logger().info('Close (x) button clicked to return to menu')

                if any([self.check_warning_screen(), self.check_coin_screen(), self.check_news_screen()]):
                    logger().info('Found layers after clicking close button')
                    self.close_screen_before_menu()

                success = self.check_tmenu_screen()

            logger().debug(f'Check Menu Screen: {success}')

        if not success:
            self.restart_counter += 1
            self.log_error('Home screen not found!')

    def click_close_button_to_menu(self):
        """[Internal]

        Tries to find and click the close (x) button of the current screen used to
        return to the main menu on POUI.

        The button is rendered as a ``wa-button`` whose icon is the delete icon
        (``fwskin_delete_ico.png``) and/or holds the ``dict-tbtnbmp`` class.

        Acts as a fallback for :func:`escape_to_main_menu` when the ESC key does
        not close the screen, without replacing the legacy ESC based navigation.

        :return: Whether a close button was found and clicked.
        :rtype: bool
        """

        term = ("wa-button[style*='fwskin_delete_ico'], "
                "wa-button[class*='dict-tbtnbmp']")

        try:
            close_button = next(iter(self.web_scrap(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                    main_container="body", twebview=False,
                                                    check_error=False)), None)

            if not close_button or not self.element_is_displayed(close_button, twebview=False):
                return False

            close_button_element = self.soup_to_selenium(close_button)

            if not close_button_element:
                return False

            logger().info('Clicking close (x) button to return to menu')
            self.scroll_to_element(close_button_element)
            self.set_element_focus(close_button_element)
            self.click(close_button_element)
            return True
        except Exception as e:
            logger().debug(f'Close button to menu not clicked: {str(e)}')
            return False


    def check_tmenu_screen(self):
        """
        [Internal]
        """
        try:
            term = "[class*='card-wrapper']"
            return self.element_is_displayed(
                next(iter(self.web_scrap(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR, 
                                         main_container="body", twebview=True)),
                     None))
        except:
            return False

    def check_layers(self, term):
        """
        [Internal]
        """

        soup = self.get_current_DOM()

        return len(list(soup.select(term)))


    def Program(self, program_name: str = "", program_desc: str = "", module: str = "", save_input: bool = True):
        """
        [Internal]

        Method that sets the program in the initial menu search field on New Home.

        :param program_name: Program code to search/execute. - **Default:** "" (empty string)
        :type program_name: str
        :param program_desc: Program description used as fallback when `program_name` is not provided. - **Default:** "" (empty string)
        :type program_desc: str
        :param module: Module abbreviation used to differentiate routines with the same name. - **Default:** "" (empty string)
        :type module: str
        :param save_input: Controls whether routine metadata should be persisted in `config`/`log`.
                   Set to **False** for internal navigations that must not overwrite the current execution context.
                   - **Default:** True
        :type save_input: bool

        Usage:

        >>> # Calling the method:
        >>> self.Program("MATA020")
        >>> self.Program("CRDA200", module="CRD")
        >>> self.Program(program_desc="About", save_input=False)
        """

        if save_input:
            self.config.routine_type = 'Program'
            self.config.routine = program_name
            self.config.routine_module = module

        if self.config.log_info_config:
            self.set_log_info_config()

        if self.config.new_log:
            if not self.log.release:
                self.log_error_newlog()

        if not self.log.program and save_input:
            self.log.program = program_name

        self.set_program(program_name, program_desc, module)

    def _ensure_load_after_program(self, timeout: int = None) -> None:
        """
        [Internal]

        Ensures the routine screen finished loading after ``set_program``.

        After confirming the program there is a slow transition while the
        elements load. On some routines the po-loading component takes longer
        than the 15s handled by :func:`_po_loading` to even appear, so relying
        only on it is not reliable.

        This method loops until one of the *expected* landing screens is rendered
        (the **browse** grid, a **wizard** dialog or the **parameters** dialog)
        and no po-loading is active on top of it. While po-loading is present
        (even if it shows up late) the screen is not considered ready and the
        method keeps waiting for the transition to finish.

        :param timeout: Maximum time, in seconds, to wait for an expected screen.
            If ``None``, uses ``config.time_out``. - **Default:** None
        :type timeout: int
        :return: None
        :rtype: None

        Usage:

        >>> self._ensure_load_after_program()
        >>> self._ensure_load_after_program(timeout=90)
        """

        if timeout is None:
            timeout = self.config.time_out / 2

        # CSS selectors that identify each expected landing screen after opening
        # a routine. Adjust here if a new landing screen needs to be supported.
        expected_screens = {            
            "new_browser": "po-table, kendo-grid, thf-grid",
            "old_browser": "[style*='fwskin_seekbar_ico']",
            "wizard": "wa-dialog wa-stepper, wa-dialog [class*='wizard'], .twizard, .dict-msdialog",
            "parameters": "wa-dialog wa-text-input, wa-dialog .dict-tget, .tmodaldialog .tget",
            "others": ("wa-tgrid, .dict-tgetdados, .dict-tcbrowse, .dict-tgrid, "
                       ".dict-twbrowse, .dict-tsbrowse, .dict-msbrgetdbase, "
                       ".dict-brgetddb, .dict-msselbr"),
        }

        logger().info("Ensuring the routine screen finished loading...")

        endtime = time.time() + timeout
        loaded_screen = None

        while time.time() < endtime:
            # Find which expected screen is currently rendered (if any).
            # The screen may be inside the twebview iframe or main document
            loaded_screen = None
            for screen_name, selector in expected_screens.items():
                if any(self.element_exists(term=selector,
                                           scrap_type=enum.ScrapType.CSS_SELECTOR,
                                           main_container='body',
                                           check_error=False,
                                           twebview=twebview)
                       for twebview in (True, False)):
                    loaded_screen = screen_name
                    break

            # Small delay so a late po-loading has time to appear on top of the
            # screen before we check for it, avoiding a false "ready" result.
            time.sleep(0.5)
            
            if loaded_screen == 'new_browser':
                self._po_loading(timeout_appear=5)

            # Ready only when an expected screen is rendered and nothing is
            # loading on top of it. While po-loading is present (even if it shows
            # up late) we keep waiting for the transition to finish.
            if loaded_screen:
                break

            loaded_screen = None
            time.sleep(1)

        if loaded_screen:
            logger().info(f"Expected screen loaded: '{loaded_screen}'.")
        else:
            logger().warning("None of the expected screens (browse, wizard, "
                             "parameters) finished loading within the timeout of "
                             f"{timeout}s.")

        return loaded_screen

    def set_program(self, program_name: str = "", program_desc: str = "", module: str = ""):
        
        self.escape_to_main_menu()

        # If restart() (WebappInternal) already handled this routine via emit, skip the rest.
        # Flags live on self.config (shared singleton) since restart() runs on WebappInternal, not here.
        if getattr(self.config, '_program_set_by_restart', False) or getattr(self.config, '_lateral_menu_set_by_restart', False):
            self.config._program_set_by_restart = False
            self.config._lateral_menu_set_by_restart = False
            logger().debug(f"Program '{program_name or program_desc}' already set by restart, skipping.")
            return

        logger().info(f"Setting program on the New Home: {program_name or program_desc}")

        success = False
        search_term = "[class*='card-wrapper']"
        match_mode = 1 if module or program_desc else 3     
        ele_hidden = None
        wtb_after = None    
        parameter_routine = 'CFGX017'  
        loaded_screen = None      

        self.wait_element(term=search_term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body')
        
        get_wtb = lambda: len(list(filter(lambda x: x.find_parent('wa-tab-view') and 
                                                    not 'hidden' in x.find_parent('wa-tab-view').attrs, 
                                    self.get_current_DOM().select('wa-tab-button'))))
        wtb_before = get_wtb()

        hide_element = next(iter(self.web_scrap(term=search_term, 
                                                scrap_type=enum.ScrapType.CSS_SELECTOR, 
                                                main_container='body')), None)
        
        self.input_value(self.language.input_set_program, program_name or program_desc, 1, exec_enter_tab=False)
        self._po_loading(timeout_appear=5)

        if not program_name and program_desc:
            self.config.routine = self._get_program_by_desc(program_desc)

        user_and_program = (
            self.config.user.strip(),
            (program_name or self.config.routine or "").strip().upper()
        )
        
        logger().debug(f'Selecting the routine...')

        self.click_po_list_box(value=program_desc, second_value=program_name, 
                                program_call=True, match_mode=match_mode)

        logger().debug(f'Routine selected!')
        
        # Module selection is performed only when the initial program is SIGAADV or SIGAMDI.
        # Once a user has made a selection, it does not need to be selected again for that same user.
        if (user_and_program not in self.selected_routines_module) and \
           ((self.config.initial_program or '').lower().strip() in ['sigaadv', 'sigamdi']):
            self._select_routine_module(module)
            self.selected_routines_module.append(user_and_program)

        self._confirm_environment_modal(timeout=120 if program_name != parameter_routine else 5)

        self.wait_element_is_not_displayed(hide_element, timeout=60)
        if (self.config.initial_program or '').lower().strip() == 'sigamdi':
            time.sleep(1)
            self.wait_element_is_not_displayed(hide_element, timeout=60)
        ele_hidden = not self.element_is_displayed(hide_element)
        logger().debug(f'New home disappeared!') if ele_hidden else logger().debug(f'New home did not disappear!')

        logger().debug(f'Waiting for a new tab to open...')
        endtime = time.time() + self.config.time_out        
        while time.time() < endtime:

            wtb_after = get_wtb()
            if wtb_before != wtb_after:
                break

            # Some routines open the news screen before their tab is created,
            # which blocks the tab from appearing until the screen is closed.
            self.close_news_screen(check_error=False)
            time.sleep(1)

        logger().debug(f'New tab opened!') if wtb_before != wtb_after else logger().debug(f'New tab did not open!')

        success = (ele_hidden) and (wtb_before != wtb_after)

        if program_name != parameter_routine:
            logger().debug(f'Closing modals after accessing the routine...') 
            self.close_after_routine(program_name)
            logger().debug(f'Modals closed!') 

        if not success:
            message = "Couldn't set the program."
            self.config.routine_type = ''
            self.config.routine = ''
            self.log_error(message)
            message = 'setUpClass - ' + message if self.log.get_testcase_stack() == 'setUpClass' else message
            self.assertTrue(False, message)
        
        loaded_screen = self._ensure_load_after_program()

        if (user_and_program not in self.closed_user_guide_routines) and \
           (loaded_screen == 'new_browser'):
            closed_user_guide = self._close_user_guide()
            if closed_user_guide:
                self.closed_user_guide_routines.append(user_and_program)

    def _confirm_environment_modal(self, timeout: int = 120) -> bool:
        """
        [Internal]

        Waits for the environment confirmation modal ("TOTVS Linha Protheus." with
        Data base/Grupo/Filial/Ambiente fields) that may appear after selecting a
        routine on the New Home, and clicks on its confirm button.

        The wait only happens when the initial program is SIGAADV or SIGAMDI.
        For any other initial program the method returns immediately, without waiting.
        If the modal does not appear within ``timeout`` the flow continues normally.

        :param timeout: Maximum time, in seconds, to wait for the modal. - **Default:** 120
        :type timeout: int
        :return: True if the modal was found and its confirm button clicked, otherwise False.
        :rtype: bool

        Usage:

        >>> self._confirm_environment_modal(timeout=120)
        """

        initial_program = (self.config.initial_program or '').strip().upper()
        if (self.config.initial_program or '').lower().strip() not in ['sigaadv', 'sigamdi']:
            return False

        dialog_term = 'wa-dialog'
        # Fields that identify the environment confirmation modal (same selectors used by
        # filling_date/filling_group/filling_branch on webapp_internal).
        required_fields = (
            "[name='dDataBase'], [name='__dInfoData']",
            "[name='cGroup'], [name='__cGroup']",
            "[name='cFil'], [name='__cFil']",
        )
        confirm_term = f"wa-button[caption='{self.language.confirm}']"

        # Elements whose nearest wa-dialog ancestor is the dialog itself
        own_elements = lambda dialog, term: [el for el in dialog.select(term)
                                             if el.find_parent(dialog_term) is dialog]
        is_environment_modal = lambda dialog: all(own_elements(dialog, field) for field in required_fields)

        logger().info(f"Waiting for the environment confirmation modal.")

        start = time.time()
        endtime = start + timeout
        while time.time() < endtime:
            dialogs = self.get_current_DOM().select(dialog_term)
            modal = next(iter(filter(lambda d: is_environment_modal(d) and
                                               self.element_is_displayed(d, twebview=False), dialogs)), None)
            if modal:
                confirm_button = next(iter(own_elements(modal, confirm_term)), None)
                if confirm_button:
                    elapsed = time.time() - start
                    logger().info(f"Environment confirmation modal found after {elapsed:.1f}s "
                                  f"Clicking on '{self.language.confirm}'.")
                    self.click(self.soup_to_selenium(confirm_button))
                    logger().debug("Environment confirmation modal: confirm button clicked.")
                    return True
            time.sleep(1)

        elapsed = time.time() - start
        logger().info(f"Environment confirmation modal not found after waiting {elapsed:.1f}s "
                      f"(timeout: {timeout}s). Skipping.")
        return False

    def _select_routine_module(self, module: str = None) -> None:
        """
        [Internal]

        Waits for the "Change module" modal to appear and selects the appropriate module.

        If ``module`` is provided, it is used directly as the visible text to be selected
        in the combo. If not provided, the first available option in the combo is selected.

        :param module: The visible text of the module to select in the "Change module" dialog.
                       If empty, the first available option will be selected. - **Default:** ""
        :type module: str
        :return: None
        """

        logger().info(f'Waiting for change module modal...')
        
        modal_found = False

        endtime = time.time() + (self.config.time_out / 10)
        while time.time() < endtime:

            container = self.get_current_container()

            if not container:
                time.sleep(1)
                continue

            if self.language.change_module in container.text:
                logger().info(f'Change module modal found!')

                if not module:
                    po_select = self.get_container_elements("po-select")
                    if not (po_select and len(po_select) >= 1):
                        self.log_error("po select doesn't found")
                    po_select_element = po_select[0].find_next('select')
                    combo = self.return_combo_object(po_select_element, shadow_root=False)
                    combo_options = list(filter(lambda x: not(x.get_attribute('disabled') or x.get_attribute('hidden')), combo.options))
                    first_option = next(iter(combo_options), None)
                    if not first_option:
                        self.log_error("first option doesn't found")
                    value = first_option.text

                else:
                    value = module

                logger().info(f'Selecting module {module}...')
                
                self.click_select(self.language.module, value, 1)
                self.click_button(self.language.confirm)

                modal_found = True

                logger().info(f'Module selected!')

                break
            
            time.sleep(1)

        if not modal_found:
            logger().info(f'Change module modal not found! Continuing execution...')

    def close_warning_screen_after_routine(self):
        from tir.technologies.core.events import emit
        emit('webapp.close_warning_screen_after_routine')

    def close_coin_screen_after_routine(self):
        from tir.technologies.core.events import emit
        emit('webapp.close_coin_screen_after_routine')

    def close_news_screen_after_routine(self):
        from tir.technologies.core.events import emit
        emit('webapp.close_news_screen_after_routine')

    def close_modal(self):
        from tir.technologies.core.events import emit
        emit('webapp.close_modal')

    def close_after_routine(self, program_name):
        # Should close all 3 only for SIGAADV and SIGAMDI, but on new home they appear regardless of initial program
        self.close_warning_screen_after_routine()
        if (self.config.initial_program or '').lower().strip() in ['sigaadv', 'sigamdi']:
            self.close_coin_screen_after_routine()
            self.close_news_screen_after_routine()

        if (self.config.initial_program.lower() == 'sigaloja' or \
            program_name.lower().startswith('loj') or \
            program_name.lower().startswith('ljl')):
            time.sleep(2)
            self.close_modal()

    def check_warning_screen(self):
        from tir.technologies.core.events import emit
        emit('webapp.check_warning_screen')

    def check_coin_screen(self):
        from tir.technologies.core.events import emit
        emit('webapp.check_coin_screen')

    def check_news_screen(self):
        from tir.technologies.core.events import emit
        emit('webapp.check_news_screen')

    def close_screen_before_menu(self):
        from tir.technologies.core.events import emit
        emit('webapp.close_screen_before_menu')

    def close_news_screen(self, check_error=True):
        from tir.technologies.core.events import emit
        emit('webapp.close_news_screen', check_error=check_error)

    def Setup(self, initial_program, date='', group='99', branch='01', module='', save_input=True):
        from tir.technologies.core.events import emit
        emit(
            'webapp.setup', 
            initial_program=initial_program,
            date=date,
            group=group,
            branch=branch,
            module=module,
            save_input=save_input
        )

    def ChangeEnvironment(self, date: str = "", group: str = "", branch: str = "", module: str = "") -> None:
        """
        Clicks on the change environment area of Protheus Webapp and
        fills the environment screen.

        :param date: The date to fill on the environment screen. - **Default:** "" (empty string)
        :type date: str
        :param group: The group to fill on the environment screen. - **Default:** "" (empty string)
        :type group: str
        :param branch: The branch to fill on the environment screen. - **Default:** "" (empty string)
        :type branch: str
        :param module: The module to fill on the environment screen. - **Default:** "" (empty string)
        :type module: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.ChangeEnvironment(date="13/11/2018", group="T1", branch="D MG 01 ")
        """

        if date:
            self.config.date = date
        if group:
            self.config.group = group
        if branch:
            self.config.branch = branch
        if module:
            self.config.module = module

        self.escape_to_main_menu()

        element = self.change_environment_element_home_screen()
        if element:
            if self.webapp_shadowroot():
                if type(element) == Tag:
                    element = self.soup_to_selenium(element)
                self.send_action(action=self.click, element=lambda: element, twebview=False)
            else:
                self.click(self.driver.find_element(By.XPATH, xpath_soup(element)))
            self.environment_screen(True)
        else:
            self.log_error("Change Environment method did not find the element to perform the click or the element was not visible on the screen.")

        self.close_warning_screen()
        self.close_coin_screen()


    def SetLateralMenu(self, menu_itens: str, program_name:str = '', module: str = '', save_input: bool = True) -> None:        
        """Navigate through New Home menu context and open a routine.

        :param menu_itens: Menu path used as fallback to derive the routine description.
        :type menu_itens: str
        :param program_name: Program code to execute when provided. - **Default:** "" (empty string)
        :type program_name: str
        :param module: Module abbreviation used to differentiate routines with the same name. - **Default:** "" (empty string)
        :type module: str
        :param save_input: Forwarded to `Program()` to control if the navigation should persist routine metadata in `config`/`log`.
                   Use **False** for temporary/internal menu navigation.
                   - **Default:** True
        :type save_input: bool
        """
        
        if not program_name:
            logger().warning(
                "\nSetLateralMenu in the New Home should receive 'program_name' and 'module' parameters. "
                "When these parameters are not provided, the routine is defined using the text after the last '>' in the 'menu_items' parameter. "
                "If multiple routines share the same description, the first is selected.\n"
            )
            
            program_desc = menu_itens.split('>')[-1].strip()
            self.Program(program_desc=program_desc, save_input=save_input)
        else:
            self.Program(program_name=program_name, module=module, save_input=save_input)


    def _click_dropdown(self, label: str = '', subitems: str = '', position: int = 1):
        """
        Click on the POUI Dropdown by label and subitems.
        https://po-ui.io/documentation/po-dropdown

        :param label: The dropdown label name
        :type label: str
        :param subitems: The dropdown subitem name
        :type subitems: List[str]
        :param position:
        :type position: int
        :return: None

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickDropdown(label='Actions', subitems='Delete')
        """

        position -= 1
        term = 'po-dropdown'
        subitems_list = self._normalize_to_list(subitems)
        success = False
        dropdown_button = None
        dropdown_selenium = None
        click_type = 1

        self.wait_element(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR)

        logger().info(f"Clicking on Dropdown: {label} -> {subitems}")

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not success:

            if label:
                dropdown_button = self.get_component_by_label(label, term, position)
            else:
                dropdown_button = self.get_container_elements(term, select_all=False, filter_displayeds=True)

            if dropdown_button:
                dropdown_selenium = self.soup_to_selenium(dropdown_button, twebview=True)
                endtime_internal = time.time() + (self.config.time_out / 3)
                while (time.time() < endtime_internal and \
                       self.get_dropdown_state(dropdown_selenium) == 'closed'):
                    self.click(dropdown_selenium, click_type=enum.ClickType(click_type))

                    time.sleep(1)
                    click_type += 1

                    if click_type > 3:
                        click_type = 1

            if dropdown_selenium and self.get_dropdown_state(dropdown_selenium) == 'open':
                dropdown_options = dropdown_selenium.find_elements(By.CSS_SELECTOR, 'po-item-list')
                if dropdown_options:
                    for subitem in subitems_list:
                        self.click_popup(subitem)
                        success = True

        if not success:
            self.log_error(f"Element '{label} -> {subitems}' doesn't found!")


    def get_component_by_label(self, label, selector, position):
        """
        Get BS object by label.
        :param label:
        :param selector:
        :param position:
        :return:
        """

        po_dropdown_label = None

        po_dropdown = self.get_container_elements(selector, filter_displayeds=True)
        if po_dropdown:
            po_dropdown_label = list(filter(lambda x: self.filter_label_element(label.strip(), x, position),
                                            po_dropdown))
        if po_dropdown_label:
            if len(po_dropdown_label) > position:
                return po_dropdown[position]


    def get_dropdown_state(self, dropdown_element):
        """
        Get the current state of a POUI Dropdown component
        https://po-ui.io/documentation/po-dropdown

        :param dropdown_element: Selenium object representing the dropdown component
        :type dropdown_element: Selenium object
        :return: Current state of the dropdown (open/closed)
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> dropdown_state = self.get_dropdown_state(dropdown_element)
        """

        if dropdown_element:
            dropdown_status = dropdown_element.find_elements(By.CLASS_NAME, 'po-dropdown-button-open')
            
            if dropdown_status:
                return 'open'
            
            return 'closed'
        else:
            return None

    def _get_thf_grid(self):
        elements_soup = []
        soup = self.get_current_DOM(twebview=True)
        container = soup.select_one("body")
        elements_soup = container.select_one("kendo-grid-toolbar")
        if elements_soup:
            browse_div = elements_soup.find_parent('thf-grid')
            return browse_div


    def _clear_browse(self, require_grid=True):
        """
        [Internal]
        Cleans the Browse: deselects the table rows, removes the active filters and clears the search input.

        :param require_grid: If False and no po-table/kendo-grid is found within config.time_out / 3,
            logs a warning and returns without cleaning, instead of failing the test case.
        :type require_grid: bool
            - **Default:** True

        :return: None
        :rtype: None

        Usage:

        >>> # Calling the method:
        >>> self._clear_browse()
        >>> self._clear_browse(require_grid=False)
        """

        self._po_loading(timeout_appear=10)

        if not require_grid:
            found = self.wait_element_timeout(
                term=self.grid_selectors["grid_containers"],
                scrap_type=enum.ScrapType.CSS_SELECTOR,
                timeout=self.config.time_out / 3,
                main_container='body',
                check_error=False,
                twebview=True,
            )
            if not found:
                logger().warning("No po-table/kendo-grid found; skipping browse cleanup.")
                return

        # The condition is evaluated again before each deselection because the
        # screen can change after the filters are removed and the input is cleared.
        if not self._is_po_button_inside_kendo_grid(self.language.filters):
            self._clear_table_selection(table_number=1, selection_type='all')

        # Without kendo-grid only the filter removal is skipped (early return inside it),
        # the remaining steps must still run.
        self._remove_filters_from_browse()

        if not self._is_po_button_inside_kendo_grid(self.language.filters):
            self._clear_table_selection(table_number=1, selection_type='all')

        self._clear_browse_input()
        self.wait_element(term=self.grid_selectors["grid_containers"], scrap_type=enum.ScrapType.CSS_SELECTOR)

        if not self._is_po_button_inside_kendo_grid(self.language.filters):
            self._clear_table_selection(table_number=1, selection_type='all')

    def _set_browse_filters(self, filters):
        """This method open and apply filters to each field
        [Internal]
        Open and apply filters to each field in a THF Browse component.

        :param filters: List of dictionaries representing filters to apply, where each dictionary's keys are field names and values are filter values.
                        A list value is only accepted for po-multiselect and thf-lookup fields.
        :type filters: list
        :return: None
        :rtype: None

        Usage:

        >>> # Calling the method:
        >>> self._set_browse_filters(filters=[{'name': 'John'}])
        >>> self._set_browse_filters(filters=[{'Status': ['Started', 'Finished']}])
        """

        self._close_user_guide(single_check=True)

        self._clear_browse()

        self.click_button(self.language.filters)

        self.wait_element_timeout('po-page-slide', scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body',
                                  timeout=10, twebview=True)

        # The guide may show up when the filter panel opens, before the first field is touched.
        self._close_user_guide(single_check=True)

        for filter_dict in filters:
            for field, value in filter_dict.items():
                logger().info(f"Setting browse filter: '{field}' = '{value}'")

                field_type, input_element = self._identify_filter_field(field) 

                if not input_element:
                    self.log_error(f"Couldn't find field '{field}' in the filter panel.")
                    continue

                logger().info(f"Field '{field}' identified as type: '{field_type}'")

                if isinstance(value, dict) and field_type != 'thf-lookup':
                    self.log_error(f"Field '{field}' is not a lookup. A dict value is only supported for lookup fields.")
                    return

                # A list is only meaningful for the multiselect; the lookup keeps converting it to text as before.
                if isinstance(value, list) and field_type not in ('po-multiselect', 'thf-lookup'):
                    self.log_error(f"The type of the value passed is not allowed for field '{field}'.")
                    return

                if field_type in ('po-input', 'po-datepicker'):
                    self._fill_input(input_element, value, field)
                    self._check_input_error_message(input_element)

                elif field_type == 'po-select':
                    self.click_select(field, value, 1)

                elif field_type == 'po-multiselect':
                    # The label matched in the panel may come from a partial match, so the real label is used
                    # to locate the component again.
                    multiselect_label = input_element.find_parent('po-multiselect').select_one('label.po-label').text.strip()
                    self.click_multiselect(multiselect_label, value, 1, False)

                elif field_type == 'thf-lookup':
                    self._set_lookup_field(input_element, value, field)

                else:
                    logger().warning(f"Unknown field type '{field_type}' for field '{field}'. Trying default input fill.")
                    self._fill_filter_input(input_element, value)

        self.click_button(self.language.apply_filters)

        self._select_first_grid_row()

    def _check_input_error_message(self, input_element):

        element_parent = None
        span_message = None
        element_parent_sel = None
        container_term = 'po-field-container'
        span_term = 'span.po-field-error-message'
        input_element_sel = lambda: self.soup_to_selenium(input_element)

        self.switch_to_iframe()

        try:
            element_parent = input_element.find_parent(container_term)
            if element_parent:
                element_parent_sel = lambda: self.soup_to_selenium(element_parent)
                span_message = element_parent_sel().find_elements(By.CSS_SELECTOR, span_term)
                span_message = next(iter(span_message), None) if span_message else None

            if span_message and self.element_is_displayed(span_message):
                message = span_message.text
                value = self.get_web_value(input_element_sel()).strip()
                logger().warning(f"An error message was found while filling the field. Message: {message} / Value: {value}")
        
        except Exception as e:
            logger().debug(f"An error occurred while trying to find an error message: {e}")


    def _select_first_grid_row(self, table_number: int = 1) -> bool:
        """
        [Internal]

        Selects the first row of the grid by clicking on it.

        When the grid is empty (placeholder row with the ``k-grid-norecords`` class showing the
        "no data found" message of the filter flow or the "no results found" message of the simple
        search flow, in the configured language), no row is selected: the method logs the
        information, returns False and does not raise an error. If the placeholder row does not
        show one of the expected messages, the default row selection is kept.

        :param table_number: Grid position when multiple grids exist on screen. - **Default:** 1
        :type table_number: int
        :return: True if the first row was selected successfully, False otherwise.
        :rtype: bool

        Usage:

        >>> # Poui internal usage:
        >>> self._select_first_grid_row()
        """
        self._po_loading()
        table = self.return_table(selector=self.grid_selectors["grid_containers"], table_number=table_number)
        if not table:
            logger().debug("Table not found.")
            return False

        rows = table.select("tbody > tr")
        if not rows:
            logger().debug("No rows found in the grid.")
            return False

        first_row = next(iter(rows))

        # An empty kendo-grid keeps a placeholder row without radio input.
        if 'k-grid-norecords' in first_row.get('class', []):
            row_text = ' '.join(first_row.get_text(' ', strip=True).split())
            # The filter flow and the simple search flow show different empty-state messages.
            expected_texts = [text for text in (getattr(self.language, 'no_data_found', ''),
                                                getattr(self.language, 'no_results_found', '')) if text]
            found_text = next((text for text in expected_texts if text.lower() in row_text.lower()), None)

            if found_text:
                logger().info(f"No data found message detected in the grid ('{found_text}'), skipping row selection.")
                return False

            logger().debug(f"Placeholder row text ('{row_text}') does not match the expected messages ({expected_texts}), keeping the default row selection.")

        self.toggle_radio(first_row)

    def _close_user_guide(self, single_check: bool = False) -> bool:
        """
        [Internal]
        
        Closes the POUI user guide popover modal if it is currently displayed on the screen.

        :param single_check: If True, the presence of the popover is checked only once, without waiting
            for it to appear. If it is present, it is closed with the usual time limit. - **Default:** False
        :type single_check: bool
        
        :return: True if the modal was successfully closed or was not present, False otherwise.
        :rtype: bool
        """
        
        term_modal = '.po-user-guide-popover'
        term_button_close = '.po-user-guide-button-close'
        timeout = self.config.time_out / 3
        endtime = time.time() + timeout

        logger().info("Waiting for user guide...")

        wait_element = lambda presence, timeout: self.wait_element_timeout(term=term_modal, timeout=timeout,
                                                                           scrap_type=enum.ScrapType.CSS_SELECTOR, 
                                                                           main_container='body', twebview=True,
                                                                           presence=presence)

        if single_check:
            present = bool(self.element_exists(term=term_modal, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                               main_container='body', check_error=False, twebview=True))
            success = not present
        else:
            success = not wait_element(True, timeout)

        log_message = "Closing user guide..." if not success else "User guide not found!"
        logger().info(log_message)

        if success:
            return success
        
        while time.time() < endtime and not success:

            button_close = self.web_scrap(term=term_button_close, 
                                          scrap_type=enum.ScrapType.CSS_SELECTOR, 
                                          main_container='body')
            button_close = next(iter(button_close), None)

            if not button_close:
                logger().debug("Close button not found, re-checking modal...")
                success = wait_element(False, 5)
                continue
            elif not self.element_is_displayed(button_close):
                logger().debug("Close button disappeared, re-checking modal...")
                success = wait_element(False, 5)
                continue

            self.poui_click(button_close)

            success = wait_element(False, 5)

        log_message = "Couldn't close user guide." if not success else "User guide closed!"
        logger().info(log_message)

        return success

    @count_time
    def _is_po_button_inside_kendo_grid(self, button_text: str) -> bool:
        """
        [Internal]

        Checks whether a po-button with the informed text is inside a kendo-grid.

        :param button_text: Label text to match in po-button.
        :type button_text: str
        :return: True when the matching po-button is inside kendo-grid, otherwise False.
        :rtype: bool
        """

        if not button_text:
            return False

        normalized_button_text = str(button_text).strip().lower()
        soup = self.get_container_elements(selector='kendo-grid', select_all=False, filter_displayeds=True)
        if soup:
            for po_button in soup.select('po-button'):
                button_label = po_button.get_text(' ', strip=True).lower()
                if button_label == normalized_button_text and po_button.find_parent('kendo-grid'):
                    return True

        return False


    def _remove_filters_from_browse(self):
        """
        [Internal]

        Clicks the "Remove Filters" button in a THF Browse component to clear all applied filters.
        Also checks for a po-tag element inside kendo-grid whose span text is
        "Remover filtros" or "Remove filters", and clicks it when found.

        :return: None
        :rtype: None

        Usage:

        >>> # Calling the method:
        >>> self._remove_filters_from_browse()
        """

        soup = self.get_current_DOM(twebview=True)
        kendo_grid = soup.select_one('kendo-grid')
        if not kendo_grid:
            logger().debug("No kendo-grid found; skipping filter removal.")
            return

        # Scenario 1: "Remove filters" or "Remove all" tag (multiple filters applied)
        remove_tag = self._get_po_tag(text=self.language.remove_filters, container_selector='kendo-grid') or \
                     self._get_po_tag(text=self.language.remove_all_filters, container_selector='kendo-grid')

        if remove_tag:
            logger().debug("Found 'Remove all filters' tag, clicking.")
            clickable = remove_tag.select_one('.po-tag-wrapper.po-clickable')
            target = clickable if clickable else remove_tag
            self.poui_click(target)
            self._po_loading(timeout_appear=10)
            return

        # Scenario 2: individual tags with "x" icon (single filter applied)
        # Refresh DOM to capture the updated state after any previous click
        soup = self.get_current_DOM(twebview=True)
        kendo_grid = soup.select_one('kendo-grid')
        if not kendo_grid:
            logger().debug("No kendo-grid found after DOM refresh; skipping filter removal.")
            return

        individual_tags = [
            tag for tag in kendo_grid.select('po-tag')
            if tag.select_one('.po-tag-remove')
        ]
        if individual_tags:
            logger().debug(f"Found {len(individual_tags)} individual filter tag(s), removing each.")
            for tag in individual_tags:
                clickable = tag.select_one('.po-tag-remove')
                self.poui_click(clickable)
                self._po_loading(timeout_appear=10)
        else:
            logger().debug("No active filter tags found; skipping filter removal.")


    def _get_po_tag(self, text: str, container_selector: str):
        """
        [Internal]

        Searches for a po-tag element inside a specified container whose span text matches
        the given text (case-insensitive).

        :param text: Text to match inside the po-tag span.
        :type text: str
        :param container_selector: CSS selector for the container to search within.
        :type container_selector: str
        :return: The matching po-tag BeautifulSoup element, or None if not found.
        :rtype: bs4.element.Tag or None
        """

        soup = self.get_current_DOM(twebview=True)
        if container_selector:
            container = soup.select_one(container_selector)
        else:
            container = soup

        if not container:
            logger().debug(f"No container found in DOM when searching for po-tag filter with selector '{container_selector}'.")
            return None

        for po_tag in container.select('po-tag'):
            span = po_tag.select_one('.po-tag-value span')
            if span and span.text.strip().lower() == text.strip().lower():
                return po_tag

        return None


    def _normalize_lookup_value(self, value, field: str = ''):
        """
        [Internal]

        Normalizes the value informed for a thf-lookup field to ``str`` or ``dict`` of ``str``.

        :param value: Value informed by the user. ``str`` or ``dict`` (column -> value).
        :type value: str or dict
        :param field: Field label, used in log messages. - **Default:** '' (empty string)
        :type field: str
        :return: The value as ``str``, or a new ``dict`` with keys and values as ``str`` keeping the
            original order. Returns ``None`` after logging an error when the value is ``None``,
            when a ``dict`` key or value is ``None``, or when the ``dict`` is empty.
        :rtype: str or dict

        Usage:

        >>> # Called internally
        >>> self._normalize_lookup_value({'code': 1, 'name': 'abc'}, 'Customer')
        """
        none_message = f"Lookup field '{field}' received None. Inform a str or a dict."

        if value is None:
            self.log_error(none_message)
            return

        if isinstance(value, dict):
            if not value:
                self.log_error(f"Lookup field '{field}' received an empty dict. Inform at least one column/value pair.")
                return

            normalized = {}
            for column, column_value in value.items():
                if column is None or column_value is None:
                    self.log_error(none_message)
                    return
                normalized[str(column)] = str(column_value)
            return normalized

        return str(value)


    def _set_lookup_field(self, input_element, value, field: str = '', search_column: str = '') -> None:
        """
        [Internal]

        Sets a thf-lookup field choosing between the quick fill and the advanced search.

        A ``str`` value without ``search_column`` is typed in the field and the first matching
        suggestion is clicked. A ``dict`` value (column -> value), or a ``str`` value with
        ``search_column``, is selected through the advanced search modal.

        :param input_element: Input element of the lookup field.
        :type input_element: bs4.element.Tag
        :param value: Value to be set. ``str`` or ``dict`` (column -> value).
        :type value: str or dict
        :param field: Field label, used in log messages. - **Default:** '' (empty string)
        :type field: str
        :param search_column: Column used to filter the advanced search when ``value`` is a ``str``.
            It is ignored when ``value`` is a ``dict``. - **Default:** '' (empty string)
        :type search_column: str
        :return: None
        :rtype: None

        Usage:

        >>> # Called internally
        >>> self._set_lookup_field(input_element, {'code': '000001', 'name': 'abc'}, 'Customer')
        """
        value = self._normalize_lookup_value(value, field)
        if value is None:
            return

        if isinstance(value, dict):
            if search_column:
                logger().info(f"Lookup field '{field}' received a dict, so search_column '{search_column}' is ignored.")
            criteria = value
        elif search_column:
            criteria = {str(search_column): value}
        else:
            self._fill_lookup_input(input_element, value, field)
            return

        self._open_lookup_advanced_search(input_element)
        self._select_lookup_advanced_row(criteria, field)


    def _open_lookup_advanced_search(self, input_element) -> None:
        """
        [Internal]

        Opens the advanced search modal of a thf-lookup field.

        Clicks the lookup input, clicks the advanced search option of its menu and waits for the loading to finish.

        :param input_element: Input element of the lookup field.
        :type input_element: bs4.element.Tag
        :return: None
        :rtype: None

        Usage:

        >>> # Called internally
        >>> self._open_lookup_advanced_search(input_element)
        """
        self._click_input(input_element)
        self._click_lookup_item(self.language.perform_advanced_search)
        self._po_loading()


    def _select_lookup_search_column(self, column: str, field: str = '') -> None:
        """
        [Internal]

        Selects a column in the search filter dropdown of the lookup advanced search modal.

        Opens the first visible po-dropdown of the current container, reads the visible po-item-list
        entries and clicks the one whose text matches the column (case-insensitive, ignoring
        leading and trailing spaces). The dropdown opening is retried for up to ``config.time_out / 3``.
        If the column is not among the items, ``log_error`` lists the available columns.

        :param column: Column name to select in the search filter.
        :type column: str
        :param field: Field label, used in log messages. - **Default:** '' (empty string)
        :type field: str
        :return: None
        :rtype: None

        Usage:

        >>> # Called internally
        >>> self._select_lookup_search_column('Code', 'Asset')
        """
        term = 'po-dropdown'
        item_term = 'po-item-list'
        click_type = 1
        dropdown_selenium = None

        self.wait_element(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR)

        logger().info(f"Selecting lookup search column: {column}")

        endtime = time.time() + (self.config.time_out / 3)
        while time.time() < endtime:
            dropdown_soup = self.get_container_elements(term, select_all=False, filter_displayeds=True)
            if dropdown_soup:
                dropdown_selenium = self.soup_to_selenium(dropdown_soup, twebview=True)
                if self.get_dropdown_state(dropdown_selenium) == 'open':
                    break
                dropdown_button = dropdown_selenium.find_elements(By.CSS_SELECTOR, 'div')
                if dropdown_button:
                    self.click(dropdown_button[0], click_type=enum.ClickType(click_type))
                    click_type = click_type + 1 if click_type < 3 else 1
            time.sleep(1)

        if not dropdown_selenium or self.get_dropdown_state(dropdown_selenium) != 'open':
            self.log_error(f"Couldn't open the lookup search filter of '{field}'.")
            return

        items = self.get_container_elements(item_term, filter_displayeds=True) or []
        wanted = column.lower().strip()
        item = next((x for x in items if x.text.lower().strip() == wanted), None)

        if not item:
            available = [x.text.strip() for x in items]
            self.log_error(f"Column '{column}' not found in the lookup search filter of '{field}'. "
                           f"Available columns: {available}")
            return

        self.poui_click(item)


    def _load_more_lookup_results(self, current_rows: int) -> bool:
        """
        [Internal]

        Clicks the "show more" button of the lookup advanced search modal and waits for new rows.

        The button is found by its ``data-thf-element="grid-show-more-button"`` attribute, so the
        method does not depend on the language. It returns False without clicking when the button
        does not exist or is disabled (the inner ``button`` has the ``disabled`` attribute; without
        it, the button is enabled). After the click, it waits
        for the loading to end and then for up to ``min(5, remaining time of config.time_out)``
        seconds, in steps of 0.5 second, for the ``tbody > tr`` count to exceed ``current_rows``.

        :param current_rows: Number of rows (``tbody > tr``) currently in the modal table.
        :type current_rows: int
        :return: True if the table got more rows after the click, False otherwise.
        :rtype: bool

        Usage:

        >>> # Called internally
        >>> rows = len(self.get_container_elements('tbody > tr'))
        >>> has_more = self._load_more_lookup_results(rows)
        """
        button_selector = 'po-button[data-thf-element="grid-show-more-button"]'
        step = 0.5

        po_button = self.get_container_elements(button_selector, select_all=False)
        if not po_button:
            logger().debug("Show more button not found in the lookup modal.")
            return False

        inner_button = po_button.find('button')
        if not inner_button:
            logger().debug("Show more button has no inner button.")
            return False

        if inner_button.has_attr('disabled'):
            logger().debug("Show more button is disabled in the lookup modal.")
            return False

        logger().info(f"Loading more results. Rows: {current_rows}")

        endtime = time.time() + self.config.time_out
        self.poui_click(inner_button)
        self._po_loading(timeout_appear=2)

        wait_end = time.time() + max(0, min(5, endtime - time.time()))
        while True:
            rows = self.get_container_elements('tbody > tr') or []
            if len(rows) > current_rows:
                return True
            if time.time() >= wait_end:
                return False
            time.sleep(step)


    def _find_lookup_row(self, criteria: Dict[str, str], field: str = ''):
        """
        [Internal]

        Finds, in the lookup advanced search modal, the first row that matches all column/value pairs.

        The table is read without waiting for it (no ``wait_element``), so each page costs no extra timeout.
        The columns of ``criteria`` are validated against the table header (case-insensitive, ignoring
        leading and trailing spaces). When no row matches, the "show more" button is used to load the next
        page and the search is repeated, until the row is found, there are no more results or
        ``config.time_out`` ends. When the table has no rows right after the search, it waits up to
        ``min(5, remaining time)`` seconds, in steps of 0.5 second, before treating it as empty.

        :param criteria: Column name and value pairs, all of them already ``str``.
        :type criteria: dict
        :param field: Field label, used in log messages. - **Default:** '' (empty string)
        :type field: str
        :return: Table element and index of the first matching row in ``tbody > tr``,
                 or None if ``log_error`` was called.
        :rtype: tuple(bs4.element.Tag, int)

        Usage:

        >>> # Called internally
        >>> table, index = self._find_lookup_row({'Code': 'A001', 'Item': '0003'}, 'Asset')
        """
        term = "[class='po-table'], po-table, kendo-grid"
        step = 0.5
        columns = list(criteria.keys())
        values = list(criteria.values())

        endtime = time.time() + self.config.time_out
        table = self.get_container_elements(term, select_all=False, filter_displayeds=True)

        wait_end = time.time() + max(0, min(5, endtime - time.time()))
        while (not table or not table.select('tbody tr')) and time.time() < wait_end:
            time.sleep(step)
            table = self.get_container_elements(term, select_all=False, filter_displayeds=True)

        while table:
            headers = self.get_headers_from_grids(table)
            found_columns = list(headers[0].keys()) if headers else []
            missing = [x for x in columns if x.strip().lower() not in found_columns]
            if missing:
                self.log_error(f"Columns {missing} not found in the lookup table of '{field}'. "
                               f"Columns found: {found_columns}")
                return

            row_count = len(table.select('tbody tr'))
            indexes = self._find_row_by_content(table, columns, values)
            if indexes:
                logger().info(f"Lookup row selected in '{field}' with {criteria}. Row index: {indexes[0]}")
                return table, indexes[0]

            if time.time() >= endtime or not self._load_more_lookup_results(row_count):
                break

            table = self.get_container_elements(term, select_all=False, filter_displayeds=True)

        self.log_error(f"Lookup row not found in '{field}' with: {criteria}.")
        return


    def _select_lookup_advanced_row(self, criteria: Dict[str, str], field: str = '') -> None:
        """
        [Internal]

        With the lookup advanced search modal open, filters by the first column/value pair of
        ``criteria``, finds the row that matches all pairs, selects its radio and clicks the select button.

        :param criteria: Column name and value pairs, all of them already ``str``. The first pair
                         is used in the search filter and all pairs are used to choose the row.
        :type criteria: dict
        :param field: Field label, used in log messages. - **Default:** '' (empty string)
        :type field: str
        :return: None
        :rtype: None

        Usage:

        >>> # Called internally
        >>> self._select_lookup_advanced_row({'Code': 'A001', 'Item': '0003'}, 'Asset')
        """
        first_column, first_value = next(iter(criteria.items()))

        self._select_lookup_search_column(first_column, field)

        self.input_value(self.language.search2, first_value, position=1, exec_enter_tab=False)
        self.click_icon(label='', class_name='an an-magnifying-glass po-fonts-icon ng-star-inserted', position=1)
        self._po_loading()

        result = self._find_lookup_row(criteria, field)
        if not result:
            return
        table, index = result

        rows = table.select('tbody > tr')
        radio = rows[index].select_one('po-radio, input[type="radio"]') if index < len(rows) else None
        if not radio:
            self.log_error("Couldn't find radio button in the lookup table row.")
            return

        self.toggle_radio(radio, True)
        self.click_button(self.language.select)


    def _fill_lookup_input(self, input_element, value: str, field: str = '') -> None:
        """
        [Internal]

        Fills a thf-lookup field by typing the value, waiting for the suggestion list,
        and clicking the first matching item.

        :param input_element: BeautifulSoup input element inside the thf-lookup.
        :type input_element: bs4.element.Tag
        :param value: Value to search and select in the lookup.
        :type value: str
        :param field: Field label, used in log messages. - **Default:** '' (empty string)
        :type field: str
        :return: None

        The whole process (erase -> fill -> wait loading -> select item) is retried until
        ``config.time_out``, in three stages. Each stage has ``time_out / 3`` and always runs
        at least one attempt, changing how the field is erased and typed:

        1. ``default``: sends the value at once; from the second attempt on, erases with CTRL+A and BACKSPACE.
        2. ``backspace_per_char``: erases with one BACKSPACE per character and ``clear()``, then sends the value.
        3. ``slow_typing``: erases like stage 2 and types one character at a time.

        The loop ends early when the suggestion list shows the "no results found" row.
        The inner steps run without ``log_error`` so a single failure doesn't end the test.

        Usage:

        >>> # Calling the method:
        >>> self._fill_lookup_input(input_element, '000001', 'Code')
        """
        loading_appear_timeout = 5
        list_timeout = 10
        min_attempt_time = loading_appear_timeout + list_timeout + 1
        typing_interval = 0.1
        stages = ('default', 'backspace_per_char', 'slow_typing')

        total_timeout = self.config.time_out
        endtime = time.time() + total_timeout
        stage_budget = total_timeout / len(stages)
        attempt = 0
        filled = False
        success = False
        no_results = False

        for stage_number, stage in enumerate(stages, start=1):
            stage_end = min(time.time() + stage_budget, endtime)
            stage_attempt = 0

            # The first attempt of each stage always runs, so every strategy is tried at least once.
            while not (success or no_results) and (stage_attempt == 0 or time.time() < stage_end):
                attempt += 1
                stage_attempt += 1
                attempt_end = stage_end if stage_attempt > 1 else max(stage_end, time.time() + min_attempt_time)
                logger().info(f"Filling lookup '{field}' with '{value}'. Attempt {attempt} "
                              f"(stage {stage_number}/{len(stages)}: {stage}).")

                if stage == 'default':
                    if attempt > 1:
                        self._erase_input_with_backspace(input_element)
                else:
                    self._erase_input_per_character(input_element)

                fill_timeout = max(attempt_end - time.time() - loading_appear_timeout - list_timeout, 1)
                filled = self._fill_input(input_element, value, field, timeout=fill_timeout, check_error=False,
                                          typing_interval=typing_interval if stage == 'slow_typing' else 0)
                if not filled:
                    logger().debug(f"Lookup '{field}' couldn't be filled on attempt {attempt}.")
                    continue

                self._po_loading(timeout_appear=min(loading_appear_timeout, max(attempt_end - time.time(), 1)))

                item_timeout = min(list_timeout, max(attempt_end - time.time(), 1))
                success = self._click_lookup_item(value, timeout=item_timeout, check_error=False)
                if not success:
                    logger().debug(f"Lookup item '{value}' not selected on attempt {attempt}.")
                    no_results = self._lookup_has_no_results()
                    if no_results:
                        logger().info(f"Lookup '{field}' shows no results for '{value}'. Stopping attempts.")

            if success or no_results:
                break

        if not success:
            if not filled:
                self.log_error(f"Couldn't set filter field '{field}' with value '{value}'.")
            else:
                self.log_error(f"Lookup item '{value}' not found in suggestion list.")

    def _erase_input_with_backspace(self, input_element) -> None:
        """
        [Internal]

        Erases the content of an input by selecting everything (CTRL+A) and pressing BACKSPACE once.
        Used before refilling a field, so the field emits the same events as a user deleting the text.

        :param input_element: BeautifulSoup input element.
        :type input_element: bs4.element.Tag
        :return: None
        """
        try:
            self.switch_to_iframe()
            input_field_element = lambda: self.soup_to_selenium(input_element)

            self.scroll_to_element(input_field_element())
            self.set_element_focus(input_field_element())
            self.click(input_field_element())

            ActionChains(self.driver).key_down(Keys.CONTROL).send_keys('a').key_up(Keys.CONTROL).send_keys(Keys.BACKSPACE).perform()
        except Exception as e:
            logger().debug(f"Error erasing input with backspace: {e}")

    def _erase_input_per_character(self, input_element, key_interval: float = 0.05) -> None:
        """
        [Internal]

        Erases the content of an input pressing BACKSPACE once per character, then makes sure it is empty
        with ``clear()`` and waits for the component to react to the empty value.
        Used when erasing everything at once doesn't make the component refresh its search.

        :param input_element: BeautifulSoup input element.
        :type input_element: bs4.element.Tag
        :param key_interval: Seconds between each BACKSPACE. - **Default:** 0.05
        :type key_interval: float
        :return: None

        Usage:

        >>> # Calling the method:
        >>> self._erase_input_per_character(input_element)
        """
        try:
            self.switch_to_iframe()
            input_field_element = lambda: self.soup_to_selenium(input_element)

            self.scroll_to_element(input_field_element())
            self.set_element_focus(input_field_element())
            self.click(input_field_element())

            current_value = self.get_web_value(input_field_element()) or ''
            logger().debug(f"Erasing {len(current_value)} character(s) with backspace.")

            input_field_element().send_keys(Keys.END)
            for _ in range(len(current_value)):
                input_field_element().send_keys(Keys.BACKSPACE)
                time.sleep(key_interval)

            if self.get_web_value(input_field_element()):
                input_field_element().clear()
        except Exception as e:
            logger().debug(f"Error erasing input per character: {e}")

        # Gives the component time to process the empty value before the next fill.
        self._po_loading(timeout_appear=1)

    def _lookup_has_no_results(self, recheck_delay: float = 1) -> bool:
        """
        [Internal]

        Checks if the displayed lookup suggestion list shows the "no results found" row.
        The row is found by its CSS class, so it works in any screen language.
        The check is repeated after ``recheck_delay`` to avoid a message left by a previous search.

        :param recheck_delay: Seconds to wait before confirming the message. - **Default:** 1
        :type recheck_delay: float
        :return: True if the "no results found" row is displayed in both checks, otherwise False.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> if self._lookup_has_no_results():
        >>>     self.log_error("Lookup item not found.")
        """
        selector = 'thf-lookup-list .thf-lookup-item-list__action_notfound'

        def is_shown():
            try:
                return bool(self.get_container_elements(selector, select_all=False, filter_displayeds=True))
            except Exception as e:
                logger().debug(f"Error checking lookup 'no results' row: {e}")
                return False

        if not is_shown():
            return False

        time.sleep(recheck_delay)
        return is_shown()

    def _click_lookup_item(self, value, timeout: int = 10, check_error: bool = True) -> bool:
        """
        [Internal]

        Clicks on the lookup list item that matches the value.

        :param value: Text to search in the suggestion list.
        :type value: str
        :param timeout: Seconds to wait for the suggestion list. - **Default:** 10
        :type timeout: int
        :param check_error: If True, calls log_error when the item isn't found. - **Default:** True
        :type check_error: bool
        :return: True if the item was found and clicked, otherwise False.
        :rtype: bool
        """
        thf_item_list = self._get_lookup_list_item(value=value.strip().lower(), timeout=timeout)

        if thf_item_list:
            item_div = thf_item_list.find_next('div')
            return bool(self.click(self.soup_to_selenium(item_div)))
            # ActionChains(self.driver).key_down(Keys.TAB).perform()

        if check_error:
            self.log_error(f"Lookup item '{value}' not found in suggestion list.")

        return False


    def _fill_input(self, input_element, value: str, field: str = '', timeout=None, check_error: bool = True,
                    typing_interval: float = 0) -> bool:
        """
        [Internal]

        Fills a standard text/date input field (po-input or po-datepicker).

        :param input_element: BeautifulSoup input element.
        :type input_element: bs4.element.Tag
        :param value: Value to type into the input.
        :type value: str
        :param timeout: Seconds to keep trying. If None, uses config.time_out. - **Default:** None
        :type timeout: float
        :param check_error: If True, calls log_error when the field can't be filled. - **Default:** True
        :type check_error: bool
        :param typing_interval: Seconds between each typed character. If 0, the value is sent at once. - **Default:** 0
        :type typing_interval: float
        :return: True if the field holds the value, otherwise False.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> self._fill_input(input_element, '000001', 'Code')
        >>> # Typing one character at a time:
        >>> self._fill_input(input_element, '000001', 'Code', typing_interval=0.1)
        """
        success = False

        endtime = time.time() + (self.config.time_out if timeout is None else timeout)
        while time.time() < endtime and not success:
            try:
                self.switch_to_iframe()

                input_field_element = lambda: self.soup_to_selenium(input_element)

                self.scroll_to_element(input_field_element())
                self.set_element_focus(input_field_element())
                self.click(input_field_element())

                try:
                    input_field_element().clear()
                except Exception as clear_error:
                    logger().debug(f"clear() failed, falling back to select-all + delete: {clear_error}")
                    ActionChains(self.driver).key_down(Keys.CONTROL).send_keys('a').key_up(Keys.CONTROL).send_keys(Keys.DELETE).perform()

                if typing_interval > 0:
                    # Typing like a user makes components that react to each key refresh their search.
                    for char in value:
                        input_field_element().send_keys(char)
                        time.sleep(typing_interval)
                else:
                    input_field_element().send_keys(value)
                ActionChains(self.driver).key_down(Keys.ENTER).perform()
                ActionChains(self.driver).key_down(Keys.TAB).perform()

                success = self.get_web_value(input_field_element()).strip() == value.strip()
            except Exception as e:
                logger().debug(f"Error filling input field: {e}")
                success = False

        if not success and check_error:
            self.log_error(f"Couldn't set filter field '{field}' with value '{value}'.")

        return success


    def _identify_filter_field(self, field_label: str):
        """
        [Internal]

        Searches for a filter field by its label inside the filter panel (po-page-slide).
        Supported types: 'po-input', 'po-datepicker', 'po-select', 'thf-lookup', 'po-multiselect'.

        Some filter panel versions render fields inside a virtualized viewport
        (``div[t-filter-viewport-row]``), where only rows scrolled into view have
        real content. When that's the case, the viewport is scrolled (see
        ``_find_filter_field_virtualized``) until the field is found or the list ends.

        Matching priority: 1) exact match already on screen, 2) exact match found
        while scrolling (virtualized only), 3) first partial (contains) match found,
        with or without scrolling.

        :param field_label: The field label text to search for.
        :type field_label: str
        :return: Tuple (component_type: str, element: Tag) or (None, None) if not found.
        :rtype: tuple
        """

        viewport_row_selector = 'div[t-filter-viewport-row]'
        field_label_normalized = field_label.strip().lower()

        filter_container = self.get_current_container()

        if not filter_container:
            logger().warning("Filter panel (po-page-slide) not found in DOM.")
            return None, None

        # Priority 1: exact match on what is already rendered (legacy behavior).
        result = self._find_filter_field_in_soup(filter_container, field_label_normalized, True)
        if result:
            component_type, input_el = result
            self._scroll_field_into_view(input_el)
            return component_type, input_el

        rows = filter_container.select(viewport_row_selector)

        if not rows:
            # Priority 3 (no virtualization available, so no scroll is possible/needed).
            result = self._find_filter_field_in_soup(filter_container, field_label_normalized, False)
            if result:
                component_type, input_el = result
                self._scroll_field_into_view(input_el)
                return component_type, input_el

            logger().warning(f"Field '{field_label}' not found in any supported component type.")
            return None, None

        # Ensures the scroll starts at the first row before scanning (priorities 2 and 3).
        self._scroll_field_into_view(rows[0])

        # Priorities 2 and 3, scrolling the virtualized viewport.
        result = self._find_filter_field_virtualized(field_label_normalized, viewport_row_selector)
        if result:
            return result

        logger().warning(f"Field '{field_label}' not found in any supported component type.")
        return None, None

    def _find_filter_field_in_soup(self, container, field_label_normalized: str, exact: bool):
        """
        [Internal]

        Searches for a filter field by label inside a BeautifulSoup container.

        :param container: BeautifulSoup container to search within.
        :type container: bs4.element.Tag
        :param field_label_normalized: Already stripped/lowered label text to search for.
        :type field_label_normalized: str
        :param exact: If True, requires an exact label match. If False, matches by "contains".
        :type exact: bool
        :return: Tuple (component_type: str, element: Tag) or None if not found. For 'po-multiselect' the
                 element is its clickable field (``div.po-multiselect-input``); for the other types it is
                 the first input/select of the component.
        :rtype: tuple or None

        Usage:

        >>> # Calling the method:
        >>> self._find_filter_field_in_soup(container, 'filial', True)
        """
        # po-multiselect goes last so the priority of the other types stays the same.
        supported_components = ['po-input', 'po-datepicker', 'po-select', 'thf-lookup', 'po-multiselect']

        for component_type in supported_components:
            for component in container.select(component_type):
                label_el = component.select_one('label, span, .po-field-container-bottom-text')
                if not label_el:
                    continue

                label_text = label_el.text.strip().lower()
                match = (label_text == field_label_normalized) if exact else (field_label_normalized in label_text)

                if match:
                    if component_type == 'po-multiselect':
                        # The first input of a multiselect is its hidden search box, not the field itself.
                        input_el = component.select_one('div.po-multiselect-input')
                    else:
                        input_el = component.select_one('input, select')
                    if input_el:
                        return component_type, input_el

        return None

    def _find_filter_field_virtualized(self, field_label_normalized: str, viewport_row_selector: str):
        """
        [Internal]

        Scrolls the virtualized filter viewport looking for the field. Assumes the
        scroll is already positioned at the first row (see ``_identify_filter_field``).

        Priority 2 (exact match) stops immediately when found. Priority 3 (first
        "contains" match) is only reserved by row index - not by Tag reference,
        since virtualization recycles a row's DOM content once it scrolls out of
        view - and is re-resolved at the end if no exact match was found.

        All ``div[t-filter-viewport-row]`` placeholders exist from the start (fixed
        count), but only rows near the rendering window have real content. A row is
        only considered to have content when it has a child tag (``row.find(True)``);
        an empty row's ``.contents`` can still report a truthy whitespace text node,
        so a plain ``bool(row.contents)`` check would be unreliable.

        The end of the list is reached when its last row has content. To advance,
        the last currently-rendered row is scrolled into view (via Selenium's
        ``scrollIntoView``, no custom Javascript offset manipulation).

        :param field_label_normalized: Already stripped/lowered label text to search for.
        :type field_label_normalized: str
        :param viewport_row_selector: CSS selector used to find each virtualized row.
        :type viewport_row_selector: str
        :return: Tuple (component_type: str, element: Tag) or None if not found.
        :rtype: tuple or None
        """
        row_has_content = lambda row: row.find(True) is not None

        contains_candidate_index = None
        endtime = time.time() + self.config.time_out

        while time.time() < endtime:
            container = self.get_current_container()
            if not container:
                break

            rows = container.select(viewport_row_selector)
            if not rows:
                break

            # Priority 2: exact match while scrolling.
            result = self._find_filter_field_in_soup(container, field_label_normalized, True)
            if result:
                component_type, input_el = result
                self._scroll_field_into_view(input_el)
                return component_type, input_el

            # Reserve the first "contains" match found (priority 3), by row index.
            if contains_candidate_index is None:
                partial_result = self._find_filter_field_in_soup(container, field_label_normalized, False)
                if partial_result:
                    _, partial_input_el = partial_result
                    contains_candidate_index = self._get_row_index_of_element(rows, partial_input_el)

            if row_has_content(rows[-1]):
                # The very last row of the fixed-size list already has content: end of list.
                break

            rendered_indices = [index for index, row in enumerate(rows) if row_has_content(row)]
            if not rendered_indices:
                break  # nothing rendered, can't progress any further

            # Advances the rendering window by scrolling its last rendered row into view.
            self._scroll_field_into_view(rows[rendered_indices[-1]])
            time.sleep(0.3)

        if contains_candidate_index is None:
            return None

        # Fall back to the reserved "contains" candidate (priority 3). Its row may have
        # scrolled back out of the rendering window by now, so scroll back to it first.
        container = self.get_current_container()
        if not container:
            return None

        rows = container.select(viewport_row_selector)
        if contains_candidate_index >= len(rows):
            return None

        self._scroll_field_into_view(rows[contains_candidate_index])
        time.sleep(0.3)

        container = self.get_current_container()
        if not container:
            return None

        result = self._find_filter_field_in_soup(container, field_label_normalized, False)
        if result:
            component_type, input_el = result
            self._scroll_field_into_view(input_el)
            return component_type, input_el

        return None

    def _get_row_index_of_element(self, rows, element):
        """
        [Internal]

        Returns the index of the ``div[t-filter-viewport-row]`` that contains
        (or is an ancestor of) the given element, among the provided rows list.

        :param rows: List of BeautifulSoup ``div[t-filter-viewport-row]`` elements.
        :type rows: list
        :param element: BeautifulSoup element to locate inside the rows.
        :type element: bs4.element.Tag
        :return: The 0-based index of the matching row, or None if not found.
        :rtype: int or None
        """
        for index, row in enumerate(rows):
            if element in row.find_all(True) or element is row:
                return index

        return None

    def _scroll_field_into_view(self, element):
        """
        [Internal]

        Scrolls a found field/row element into the visible area of the screen,
        using Selenium's native scroll (via the existing ``scroll_to_element``
        helper), ensuring it can be properly located/focused/clicked right after.

        :param element: BeautifulSoup element to be scrolled into view.
        :type element: bs4.element.Tag
        """
        try:
            selenium_element = self.soup_to_selenium(element, twebview=True)
            if selenium_element:
                self.scroll_to_element(selenium_element)
        except Exception as e:
            logger().debug(f"_scroll_field_into_view: couldn't scroll element into view - {str(e)}")


    def _get_lookup_list_item(self, value: str, timeout: int = 10):
        """
        [Internal]

        Searches for a matching item inside a thf-lookup-list by the given value.

        :param value: The text value to search for in the list items.
        :type value: str
        :param timeout: Seconds to wait for the thf-lookup-list. - **Default:** 10
        :type timeout: int
        :return: The matching BeautifulSoup <li> element or None if not found.
        :rtype: bs4.element.Tag or None
        """
        value_normalized = value.strip().lower()
        term = 'thf-lookup-list'

        self.wait_element_timeout(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                  timeout=timeout, twebview=True)

        lookup_list = self.get_container_elements(term, select_all=False, filter_displayeds=True)

        if not lookup_list:
            logger().warning("thf-lookup-list not found in DOM.")
            return None

        items = lookup_list.select('li')
        return next(
            (item for item in items if value_normalized in item.text.strip().lower()),
            None
        )


    def _find_search_browse(self, panel_name=None):
        """

        :param panel_name:
        :return:
        """
        browse_div = []

        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and not browse_div):
            browse_div = self._get_thf_grid()

        if not browse_div:
            self.log_error("Couldn't find search browse.")

        return browse_div

    def SetButton(self, button, sub_item="", position=1, check_error=True):
        """
        Legacy webapp adaptation for POUI. Wraps click_button with specific button mapping rules.

        :param button: Button name to click
        :type button: str
        :param sub_item: Subitem for specific button actions (e.g., 'Excluir' for 'Outras Ações') - **Default:** ""
        :type sub_item: str
        :param position: Position which element is located - **Default:** 1
        :type position: int
        :param check_error: Whether to check for errors - **Default:** True
        :type check_error: bool
        """

        self._po_loading()

        button_normalized = str(button).lower().strip() if button is not None else ""
        sub_item_normalized = str(sub_item).lower().strip() if sub_item is not None else ""

        # Map legacy button names to their POUI equivalents.
        button_dict = {
            self.language.old_browse_edit.lower().strip() : self.language.new_browse_edit.lower().strip(),
            self.language.old_browse_delete.lower().strip() : self.language.new_browse_delete.lower().strip(),
            self.language.old_browse_insert.lower().strip() : self.language.new_browse_insert.lower().strip(),
            self.language.old_browse_other_actions.lower().strip() : self.language.new_browse_other_actions.lower().strip()
        }

        attr_row_selected_number = 'data-kendo-grid-item-index'
        has_other_actions_button = lambda: bool(self.return_main_element(self.language.old_browse_other_actions.lower().strip(), 0, 
                                                                         selector='po-button, po-dropdown', container=False))

        # In the new browse, the view action is available as an icon in each row.
        if button_normalized == self.language.view.lower().strip():
            table = self.return_table(selector=self.grid_selectors["grid_containers"], table_number=1)
            if not table:
                self.log_error("Couldn't find the browse grid.")
                return

            rows = table.select("tbody > tr")
            if not rows:
                self.log_error("Couldn't find any data in the browse grid.")
                return

            row_selected = table.select("tbody > tr[aria-selected='true']")
            row_selected_number = 1
            
            # Get the first selected row.
            if row_selected:                
                row_selected = next(iter(row_selected))
                row_selected_number = row_selected.get(attr_row_selected_number)
                row_selected_number = int(row_selected_number)+1 if row_selected_number and row_selected_number.isnumeric() else 1
            else:
                # If no row is selected, assume row_selected_number as 1
                row_selected_number = 1
            
            self.click_icon(label='', class_name='an an-arrow-up-right ng-star-inserted', position=row_selected_number)

        else:
            
            # In the new browse, delete is no longer nested under other actions.
            if button_normalized == self.language.other_actions.lower().strip() and sub_item_normalized == self.language.old_browse_delete.lower().strip():
                button_text = sub_item

            # Preserve the original "Other Actions" label when that button already exists in the screen.
            elif button_normalized == self.language.other_actions.lower().strip() and has_other_actions_button():
                button_text = button

            else:
                button_text = button_dict.get(button_normalized, button)

            self.click_button(button=button_text, position=position,
                              selector="po-button, po-dropdown", container=False)

            # Handle dropdown item clicks.
            if sub_item and sub_item_normalized != self.language.old_browse_delete.lower().strip():
                for item in map(str.strip, sub_item.split(',')):
                    if item:
                        self.click_popup(item)

    def set_button_webapp(self, button, sub_item="", position=1, check_error=True):
        from tir.technologies.core.events import emit
        emit('webapp.set_button', button=button, sub_item=sub_item, position=position, check_error=check_error)

    def set_button_exit(self):

        self.click_icon(label='', class_name='an an-sign-out', position=1)
        self.set_button_webapp(button=self.language.yes, position=1,
                               check_error=False)

    def SearchBrowse(self, term="", key=None, identifier=None,
                     index=False, column=None, filters=None) -> None:
        """
        Applies THF browse filters when ``filters`` is informed.
        When ``filters`` is not informed, performs simple search in the browse input
        using the longest token from ``term`` (same behavior as WebappInternal).

        :param term: The term that must be searched.
        :type term: str
        :param key: Maintained for interface compatibility with WebappInternal.SearchBrowse.
        :type key: str
        :param identifier: Maintained for interface compatibility with WebappInternal.SearchBrowse.
        :type identifier: str
        :param index: Maintained for interface compatibility with WebappInternal.SearchBrowse.
        :type index: bool
        :param column: Maintained for interface compatibility with WebappInternal.SearchBrowse.
        :type column: str
        :param filters: Filters to apply on THF Browse. If provided, routes to filter flow.
        :type filters: dict or list
        :return: None
        :rtype: None

        .. note::
            Parameters key, identifier, index and column are not applicable in POUI context.
            They exist only for interface compatibility with WebappInternal.SearchBrowse.
        """
        self._po_loading()

        if filters:
            self._set_browse_filters(filters=filters)
            return
        elif term:
            search_text = self.longest_word(term)
            logger().info("Filters not provided for SearchBrowse, performing simple search with the longest word in the term: " + search_text)
            self._close_user_guide(single_check=True)
            self._simple_search_thf_browse(search_text)
            self._select_first_grid_row()
            return


    def _simple_search_thf_browse(self, search_text: str, browse_div=None) -> bool:
        """
        [Internal]

        Fills the THF browse search input with a text and submits Enter.

        :param search_text: Text to search in the THF browse input.
        :type search_text: str
        :param browse_div: Optional browse container element. If not informed, the first grid is used.
        :type browse_div: bs4.element.Tag
        :return: True when the input is filled successfully, otherwise False.
        :rtype: bool
        """
        if browse_div is None:
            browse_div = self.return_table(selector=self.grid_selectors["grid_containers"], table_number=1)

        if not browse_div:
            logger().warning("_simple_search_thf_browse: couldn't find browse grid")
            return False


        search_input = browse_div.select_one('po-input[p-icon="ICON_SEARCH"] input')

        if not search_input:
            logger().warning("_simple_search_thf_browse: couldn't find po-input[p-icon='ICON_SEARCH'] input")
            return False

        selenium_input = lambda: self.soup_to_selenium(search_input, twebview=True)

        current_value = ''
        try_counter = 1
        endtime = time.time() + self.config.time_out

        while time.time() < endtime and current_value.strip() != search_text.strip():
            try:
                self.scroll_to_element(selenium_input())
                self.set_element_focus(selenium_input())
                self.click(selenium_input())
                selenium_input().clear()
                selenium_input().send_keys(search_text)
                self.send_keys(selenium_input(), Keys.ENTER)


                current_value = self.get_web_value(selenium_input())
            except Exception as e:
                logger().debug(str(e))
                try_counter += 1

        if current_value.strip() != search_text.strip():
            self.log_error(f"_simple_search_thf_browse: couldn't fill search input with value '{search_text}'")
            return False

        return True


    def _clear_browse_input(self, browse_div=None) -> bool:
        """
        [Internal]

        Clears the THF browse search input when it contains text.

        :param browse_div: Optional browse container element. If not informed, the first grid is used.
        :type browse_div: bs4.element.Tag
        :return: True when the input is empty (or already empty), otherwise False.
        :rtype: bool
        """
        logger().info("Clearing browse search input.")
        if browse_div is None:
            browse_div = self.return_table(selector=self.grid_selectors["grid_containers"], table_number=1)

        if not browse_div:
            logger().warning("_clear_browse_input: couldn't find browse grid")
            return False

        search_input = browse_div.select_one('po-input[p-icon="ICON_SEARCH"] input')

        if not search_input:
            logger().warning("_clear_browse_input: couldn't find input search")
            return False

        selenium_input = lambda: self.soup_to_selenium(search_input, twebview=True)

        current_value = ''
        try:
            current_value = self.get_web_value(selenium_input()) or ''
        except Exception as e:
            logger().debug(f"_clear_browse_input: exception getting current input value - {str(e)}")

        if not current_value.strip():
            logger().debug("_clear_browse_input: search input already empty, skipping clear action")
            return True

        endtime = time.time() + self.config.time_out

        while time.time() < endtime and current_value.strip():
            try:
                self.scroll_to_element(selenium_input())
                self.set_element_focus(selenium_input())
                self.click(selenium_input())
                selenium_input().clear()
                self.send_keys(selenium_input(), Keys.ENTER)
                self._po_loading(timeout_appear=10)

                current_value = self.get_web_value(selenium_input())
                if not current_value or not current_value.strip():
                    return True
            except Exception as e:
                logger().debug(f"_clear_browse_input: exception clearing input - {str(e)}")

        self.log_error("_clear_browse_input: couldn't clear browse search input")
        return False


    def longest_word(self, string: str) -> str:
        """
        [Internal]

        Returns the longest word from a given string.

        :param string: Input text to inspect.
        :type string: str
        :return: Longest token in the text. Returns empty string for empty input.
        :rtype: str
        """
        words = string.split()

        if not words:
            return ""

        return max(words, key=len)

    def click_look_up_thf(self, label: str, search_value: Union[str, Dict[str, str]], search_column: str = '', position: int = 1) -> None:
        """
        [Internal]

        Interacts with THF (Totvs Lookup Field) to select a value.

        A ``str`` without ``search_column`` fills the field and selects the first item of the suggestion list.
        A ``dict`` (column -> value) selects the row through the advanced search, filtering by every pair.
        A ``str`` with ``search_column`` is the same as a ``dict`` with a single pair.

        :param label: The label/name of the lookup field to interact with
        :type label: str
        :param search_value: The value to search for. ``str`` or ``dict`` mapping column names to values.
        :type search_value: str or dict
        :param search_column: Column name used to filter the advanced search when ``search_value`` is a ``str``.
            It is ignored when ``search_value`` is a ``dict``. - **Default:** '' (empty string)
        :type search_column: str
        :param position: Position of the field element if multiple fields with same label exist. - **Default:** 1
        :type position: int

        :return: None
        :rtype: None

        Usage:

        >>> # Fills the field and selects the first item of the list
        >>> poui_internal.click_look_up_thf('Customer', '000001')
        >>> # Advanced search filtered by one column
        >>> poui_internal.click_look_up_thf('Customer', '000001', search_column='code')
        >>> # Same as the previous call
        >>> poui_internal.click_look_up_thf('Customer', {'code': '000001'})
        >>> # Advanced search filtered by several columns
        >>> poui_internal.click_look_up_thf('Customer', {'code': '000001', 'name': 'abc'})
        """

        logger().info(f"Clicking on LookUp: {label}")

        try:
            input_field = self.return_input_element(label, position, term=self.elements_terms.get('input'))
            self._set_lookup_field(input_field, search_value, label, search_column)
        except Exception as e:
            self.log_error(f"Failed to interact with THF lookup field '{label}': {str(e)}")

    def click_radio(self, label: str, active: bool = True, position: int = 1):
        """
        [Internal]

        Locates a po-radio element by its label and toggles it to the desired state.

        :param label: Visible label text of the radio button.
        :type label: str
        :param active: Target state. True = selected, False = not selected. - **Default:** True
        :type active: bool
        :param position: 1-based index when multiple radios share the same label. - **Default:** 1
        :type position: int
        """
        logger().info(f"Clicking on radio input {label}")

        radio = self.find_radio_by_label(label=label, position=position)

        self.toggle_radio(radio, active)

    def find_radio_by_label(self, label: str, position: int = 1):
        """
        [Internal]

        Finds a po-radio or input[type='radio'] element by its visible label text.

        :param label: Visible label text to match (case-insensitive).
        :type label: str
        :param position: 1-based index when multiple radios share the same label. - **Default:** 1
        :type position: int
        :return: The matching BeautifulSoup element.
        :rtype: bs4.element.Tag
        """
        logger().debug(f"Finding radio input by label {label}...")

        term = "po-radio, input[type='radio']"
        position -= 1

        radios = self.get_container_elements(term, filter_displayeds=True)

        if not radios:
            self.log_error("Couldn't find any radio element")

        radios = list(filter(lambda x: x.text.lower().strip() == label.lower().strip(), radios))

        if not (radios and len(radios) -1 >= position):
            self.log_error(f"Couldn't find radio element with label: {label}.")

        logger().debug(f"Radio input found.")

        return radios[position]

    def _toaster_normalize(self, text):
        """
        [Internal]

        Normalizes a text for comparison: removes every white space and lowers the case.

        :param text: Text to be normalized. None is handled as an empty text.
        :type text: str
        :return: The text without white spaces and in lower case.
        :rtype: str
        """
        return re.sub(r'\s+', '', text or '').lower()

    def _toaster_text_matches(self, expected, found, contains=False):
        """
        [Internal]

        Compares the expected and the found toaster texts, ignoring case and white spaces.

        :param expected: Text expected.
        :type expected: str
        :param found: Text found in the toaster.
        :type found: str
        :param contains: If True, the found text only needs to contain the expected text. - **Default:** False
        :type contains: bool
        :return: True if the texts match.
        :rtype: bool
        """
        expected = self._toaster_normalize(expected)
        found = self._toaster_normalize(found)

        return expected in found if contains else expected == found

    def _toaster_log_text(self, text, limit=30):
        """
        [Internal]

        Prepares a toaster text to be shown in an error message: collapses white spaces and
        cuts the text at the limit, adding '...' only when something was cut.

        :param text: Text to be shown.
        :type text: str
        :param limit: Maximum number of characters kept before the '...'. - **Default:** 30
        :type limit: int
        :return: The text ready for the log.
        :rtype: str
        """
        text = ' '.join((text or '').split())

        return f"{text[:limit]}..." if len(text) > limit else text

    def _get_visible_toasters(self):
        """
        [Internal]

        Scrapes the page and returns the visible po-toaster elements, in DOM order.

        :return: The visible toasters (div.po-toaster).
        :rtype: list of bs4.element.Tag
        """
        # Searched in the whole body: the toaster is a global notification, not tied to the current container.
        return self.web_scrap(term='div.po-toaster', scrap_type=enum.ScrapType.CSS_SELECTOR,
                              main_container='body', check_error=False, check_help=False, twebview=True)

    def _is_expected_toaster(self, toaster, message, support_message, contains):
        """
        [Internal]

        Checks if a po-toaster matches the informed texts. An empty text is not checked.

        :param toaster: The toaster element (div.po-toaster).
        :type toaster: bs4.element.Tag
        :param message: Message expected. If empty, the message is not checked.
        :type message: str
        :param support_message: Support message expected. If empty, the support message is not checked.
        :type support_message: str
        :param contains: If True, the found text only needs to contain the expected text.
        :type contains: bool
        :return: True if every informed text matches.
        :rtype: bool
        """
        if message and not self._toaster_text_matches(message, self._get_toaster_message(toaster), contains):
            return False

        if support_message and not self._toaster_text_matches(support_message, self._get_toaster_support_message(toaster), contains):
            return False

        return True

    def _wait_toaster(self, message, support_message, contains):
        """
        [Internal]

        Waits, up to the config time_out, until a visible po-toaster matches the informed texts, in any
        position. Toasters with other texts are ignored while it waits. If none matches, logs the error.

        :param message: Message expected. If empty, the message is not checked.
        :type message: str
        :param support_message: Support message expected. If empty, the support message is not checked.
        :type support_message: str
        :param contains: If True, the found text only needs to contain the expected text.
        :type contains: bool
        :return: The first toaster, in DOM order, that matches the texts.
        :rtype: bs4.element.Tag
        """
        toaster = None
        toasters = []
        endtime = time.time() + self.config.time_out

        while time.time() < endtime and not toaster:
            # The page is scraped again at each turn, so no reference to a previous element is kept.
            # A toaster with other texts does not stop the wait: the expected one may still appear.
            toasters = self._get_visible_toasters() or []
            toaster = next(iter(filter(lambda x: self._is_expected_toaster(x, message, support_message, contains), toasters)), None)

            if not toaster:
                time.sleep(0.5)

        if not toaster:
            self._log_toaster_mismatch(message, support_message, contains, toasters)

        return toaster

    def _log_toaster_mismatch(self, message, support_message, contains, toasters):
        """
        [Internal]

        Logs the error for the end of the wait, when no toaster matched the informed texts. The error is
        chosen from the toasters of the last scrape: none on screen, message differs or support message differs.

        :param message: Message expected. If empty, only the support message was informed.
        :type message: str
        :param support_message: Support message expected.
        :type support_message: str
        :param contains: If True, the found text only needed to contain the expected text.
        :type contains: bool
        :param toasters: The visible toasters of the last scrape.
        :type toasters: list of bs4.element.Tag
        """
        if not toasters:
            self.log_error(f"Toaster not found: '{self._toaster_log_text(message or support_message)}'")

        elif message:
            same_message = next(iter(filter(lambda x: self._toaster_text_matches(message, self._get_toaster_message(x), contains), toasters)), None)

            if same_message:
                # The message is on screen, so what differs is the support message.
                found = self._get_toaster_support_message(same_message)
                self.log_error(f"Toaster support message doesn't match. Expected: '{self._toaster_log_text(support_message)}'. "
                               f"Found: '{self._toaster_log_text(found)}'")
            else:
                found = self._get_toaster_message(toasters[0])
                self.log_error(f"Toaster message doesn't match. Expected: '{self._toaster_log_text(message)}'. "
                               f"Found: '{self._toaster_log_text(found)}'")

        else:
            found = self._get_toaster_support_message(toasters[0])
            self.log_error(f"Toaster support message doesn't match. Expected: '{self._toaster_log_text(support_message)}'. "
                           f"Found: '{self._toaster_log_text(found)}'")

    def _get_toaster_message(self, toaster):
        """
        [Internal]

        Gets the main message of a po-toaster, without the support message.

        :param toaster: The toaster element (div.po-toaster).
        :type toaster: bs4.element.Tag
        :return: The message text, or an empty text if the toaster has no message.
        :rtype: str
        """
        message_div = toaster.select_one('.po-toaster-message')

        if not message_div:
            return ''

        # Direct text only: the support message is a child div, so message_div.text would mix both.
        return ' '.join(message_div.find_all(string=True, recursive=False))

    def _get_toaster_support_message(self, toaster):
        """
        [Internal]

        Gets the support message of a po-toaster.

        :param toaster: The toaster element (div.po-toaster).
        :type toaster: bs4.element.Tag
        :return: The support message text, or an empty text if the toaster has no support message.
        :rtype: str
        """
        support = toaster.select_one('.po-toaster-support-message')

        return support.get_text() if support else ''

    def _click_toaster_action(self, toaster):
        """
        [Internal]

        Clicks on the action button of a po-toaster, whatever its text. Retries until the click is
        completed or the config time_out is reached. After a completed click it does not click again.

        :param toaster: The toaster element (div.po-toaster).
        :type toaster: bs4.element.Tag
        """
        action_button = toaster.select_one('.po-toaster-action button')

        if not action_button:
            self.log_error("Toaster action button not found")

        clicked = False
        endtime = time.time() + self.config.time_out

        while time.time() < endtime and not clicked:
            element = self.soup_to_selenium(action_button, twebview=True)
            clicked = bool(element) and self.click(element, click_type=enum.ClickType.SELENIUM)

            if not clicked:
                time.sleep(0.5)

        if not clicked:
            self.log_error("Couldn't click on toaster action button")

    def _close_toaster(self, toaster):
        """
        [Internal]

        Clicks on the close button of a po-toaster until that toaster is no longer visible,
        up to the config time_out. Only the toaster that was checked is closed: its message and
        support message are read from the toaster itself and kept to recognize it on each turn.

        :param toaster: The toaster element (div.po-toaster) that was checked.
        :type toaster: bs4.element.Tag
        """
        if not toaster.select_one('.po-toaster-close button'):
            self.log_error("Toaster close button not found")

        toaster_xpath = xpath_soup(toaster)
        message = self._get_toaster_message(toaster)
        support = self._get_toaster_support_message(toaster)
        # Both texts are kept, even the one the caller did not inform, to tell this toaster from another one.
        expected = (self._toaster_normalize(message), self._toaster_normalize(support))
        closed = False
        endtime = time.time() + self.config.time_out

        while time.time() < endtime and not closed:
            # The page is scraped again at each turn, so a re-render does not leave a stale reference.
            current = next(iter(filter(lambda x: xpath_soup(x) == toaster_xpath, self._get_visible_toasters() or [])), None)

            if not current or (self._toaster_normalize(self._get_toaster_message(current)),
                               self._toaster_normalize(self._get_toaster_support_message(current))) != expected:
                # Gone or hidden: what is on screen is what counts. Other texts at the same
                # XPath mean another toaster took the place of the closed one, so it is never clicked.
                closed = True
            else:
                close_button = current.select_one('.po-toaster-close button')
                element = self.soup_to_selenium(close_button, twebview=True) if close_button else None

                if element:
                    self.click(element, click_type=enum.ClickType.SELENIUM)
                    time.sleep(0.5)
                else:
                    # The close button no longer exists, so there is nothing left to click.
                    closed = True

        if not closed:
            self.log_error(f"Couldn't close the toaster message: '{self._toaster_log_text(message or support)}'")
        else:
            logger().info("Toaster closed.")

    def check_toaster(self, message: str = '', support_message: str = '', contains: bool = False,
                      click_action: bool = False, click_close: bool = False):
        """
        [Internal]

        Waits for a visible po-toaster whose informed texts match, wherever it is on the screen, and
        optionally clicks on its action button or closes it. At least one of message and support_message
        must be informed; the one left empty is not checked.

        :param message: Toaster message expected. If empty, it is not checked. - **Default:** ''
        :type message: str
        :param support_message: Toaster support message expected. If empty, it is not checked. - **Default:** ''
        :type support_message: str
        :param contains: If True, the found text only needs to contain the expected text. - **Default:** False
        :type contains: bool
        :param click_action: Clicks on the toaster action button. - **Default:** False
        :type click_action: bool
        :param click_close: Clicks on the toaster close button until the toaster disappears. - **Default:** False
        :type click_close: bool
        """
        if message:
            logger().info(f"Checking toaster message '{message}'...")
        else:
            logger().info(f"Checking toaster support message '{support_message}'...")

        # Validations come before any wait or click.
        if not message and not support_message:
            self.log_error("message or support_message is required")

        if click_action and click_close:
            self.log_error("click_action and click_close can't be used together")

        toaster = self._wait_toaster(message, support_message, contains)

        logger().info("Toaster checked!")

        # Clicks only after the expected toaster was found.
        if click_action:
            self._click_toaster_action(toaster)
        elif click_close:
            self._close_toaster(toaster)

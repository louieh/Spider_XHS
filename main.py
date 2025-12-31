import json
import os
import random
from loguru import logger
from apis.xhs_pc_apis import XHS_Apis
from xhs_utils.common_util import init
from xhs_utils.data_util import handle_note_info, download_note, save_to_xlsx
import time


class Data_Spider:
    def __init__(self):
        self.xhs_apis = XHS_Apis()

    def spider_note(self, note_url: str, cookies_str: str, proxies=None):
        """
        爬取一个笔记的信息
        :param note_url:
        :param cookies_str:
        :return:
        """
        note_info = None
        try:
            success, msg, note_info = self.xhs_apis.get_note_info(
                note_url, cookies_str, proxies
            )
            if success:
                note_info = note_info["data"]["items"][0]
                note_info["url"] = note_url
                note_info = handle_note_info(note_info)
        except Exception as e:
            success = False
            msg = e
            print(f"爬取笔记信息异常, note_info: {note_info}")
        print(f"爬取笔记信息 {note_url}: {success}, msg: {msg}")
        return success, msg, note_info

    def spider_some_note(
        self,
        notes: list,
        cookies_str: str,
        base_path: dict,
        save_choice: str,
        excel_name: str = "",
        proxies=None,
    ):
        """
        爬取一些笔记的信息
        :param notes:
        :param cookies_str:
        :param base_path:
        :return:
        """
        if (save_choice == "all" or save_choice == "excel") and excel_name == "":
            raise ValueError("excel_name 不能为空")
        note_list = []
        for i, note_url in enumerate(notes):
            print(f"---- 正在爬取第 {i+1} 个笔记 ----")
            success, msg, note_info = self.spider_note(note_url, cookies_str, proxies)
            time.sleep(random.uniform(1, 5))
            if note_info is not None and success:
                note_list.append(note_info)
        for note_info in note_list:
            if save_choice == "all" or "media" in save_choice:
                download_note(note_info, base_path["media"], save_choice)
        if save_choice == "all" or save_choice == "excel":
            file_path = os.path.abspath(
                os.path.join(base_path["excel"], f"{excel_name}.xlsx")
            )
            save_to_xlsx(note_list, file_path)

    def spider_some_note_custom(
        self, cookies_str, base_path, download_num=None, proxies=None
    ):
        """
        从xhs_user_notes_json.json读取笔记列表，判断noteid是否已下载，未下载则下载并保存，下载失败则停止。
        下载过的noteid和结果持久化到downloaded_noteids.json和downloaded_notes.json，可追加，支持重复调用。
        """
        notes_json_path = os.path.abspath(
            os.path.join(base_path["excel"], "xhs_user_notes_json.json")
        )
        noteid_cache_path = os.path.abspath(
            os.path.join(base_path["excel"], "downloaded_noteids.json")
        )
        notes_cache_path = os.path.abspath(
            os.path.join(base_path["excel"], "downloaded_notes.json")
        )

        # 读取所有笔记
        with open(notes_json_path, "r", encoding="utf-8") as f:
            all_note_info = json.load(f)
        print(f"=== 笔记总数量: {len(all_note_info)}")

        # 读取已下载noteid
        if os.path.exists(noteid_cache_path):
            with open(noteid_cache_path, "r", encoding="utf-8") as f:
                downloaded_noteids = set(json.load(f))
        else:
            downloaded_noteids = set()
        downloaded_noteids_num = len(downloaded_noteids)
        print(f"=== 当前noteid数量: {downloaded_noteids_num}")

        # 读取已下载内容
        if os.path.exists(notes_cache_path):
            with open(notes_cache_path, "r", encoding="utf-8") as f:
                downloaded_notes = json.load(f)
        else:
            downloaded_notes = []
        downloaded_notes_num = len(downloaded_notes)
        print(f"=== 当前已下载笔记数量: {downloaded_notes_num}")

        cur_download_num = 0
        for idx, simple_note_info in enumerate(all_note_info):

            note_id = simple_note_info.get("note_id")
            xsec_token = simple_note_info.get("xsec_token")
            if not note_id or not xsec_token:
                print(f"---- 笔记信息不完整，跳过, note: {idx} ----")
                continue
            if note_id in downloaded_noteids:
                continue

            print(f"---- 正在爬取第 {idx+1} 个笔记 ----")
            note_url = (
                f"https://www.xiaohongshu.com/explore/{note_id}?xsec_token={xsec_token}"
            )
            success, msg, note_info = self.spider_note(note_url, cookies_str, proxies)
            time.sleep(random.uniform(8, 15))
            if not success:
                print(f"下载失败: {note_id}, msg: {msg}, 停止运行")
                break
            if note_info is not None:
                downloaded_noteids.add(note_id)
                downloaded_notes.append(note_info)
                cur_download_num += 1
                if download_num is not None and cur_download_num >= download_num:
                    break

        print(
            f"=== 最终noteid数量: {len(downloaded_noteids)}, 增加: {len(downloaded_noteids) - downloaded_noteids_num}"
        )
        print(
            f"=== 最终已下载笔记数量: {len(downloaded_notes)}, 增加: {len(downloaded_notes) - downloaded_notes_num}"
        )
        with open(noteid_cache_path, "w", encoding="utf-8") as f:
            json.dump(list(downloaded_noteids), f, ensure_ascii=False, indent=2)
        with open(notes_cache_path, "w", encoding="utf-8") as f:
            json.dump(downloaded_notes, f, ensure_ascii=False, indent=2)

    def spider_user_all_note_list(
        self,
        user_url: str,
        cookies_str: str,
        base_path: dict,
        excel_name: str = "",
        proxies=None,
    ):
        """
        获取一个用户的所有笔记列表，并保存到json文件
        :param user_url:
        :param cookies_str:
        :return:
        """
        note_list = []
        try:
            success, msg, all_note_info = self.xhs_apis.get_user_all_notes(
                user_url, cookies_str, proxies
            )
            if success:
                logger.info(f"用户 {user_url} 作品数量: {len(all_note_info)}")
                note_list = all_note_info
                file_path = os.path.abspath(
                    os.path.join(base_path["excel"], f"{excel_name}.json")
                )
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(note_list, f, ensure_ascii=False, indent=2)
        except Exception as e:
            success = False
            msg = e
        logger.info(f"获取用户所有笔记列表 {user_url}: {success}, msg: {msg}")
        return note_list, success, msg

    def spider_user_all_note(
        self,
        user_url: str,
        cookies_str: str,
        base_path: dict,
        save_choice: str,
        excel_name: str = "",
        proxies=None,
    ):
        """
        爬取一个用户的所有笔记
        :param user_url:
        :param cookies_str:
        :param base_path:
        :return:
        """
        note_list = []
        try:
            success, msg, all_note_info = self.xhs_apis.get_user_all_notes(
                user_url, cookies_str, proxies
            )
            if success:
                logger.info(f"用户 {user_url} 作品数量: {len(all_note_info)}")
                for simple_note_info in all_note_info:
                    note_url = f"https://www.xiaohongshu.com/explore/{simple_note_info['note_id']}?xsec_token={simple_note_info['xsec_token']}"
                    note_list.append(note_url)
            if save_choice == "all" or save_choice == "excel":
                excel_name = user_url.split("/")[-1].split("?")[0]
            self.spider_some_note(
                note_list, cookies_str, base_path, save_choice, excel_name, proxies
            )
        except Exception as e:
            success = False
            msg = e
        logger.info(f"爬取用户所有视频 {user_url}: {success}, msg: {msg}")
        return note_list, success, msg

    def spider_some_search_note(
        self,
        query: str,
        require_num: int,
        cookies_str: str,
        base_path: dict,
        save_choice: str,
        sort_type_choice=0,
        note_type=0,
        note_time=0,
        note_range=0,
        pos_distance=0,
        geo: dict = None,
        excel_name: str = "",
        proxies=None,
    ):
        """
        指定数量搜索笔记，设置排序方式和笔记类型和笔记数量
        :param query 搜索的关键词
        :param require_num 搜索的数量
        :param cookies_str 你的cookies
        :param base_path 保存路径
        :param sort_type_choice 排序方式 0 综合排序, 1 最新, 2 最多点赞, 3 最多评论, 4 最多收藏
        :param note_type 笔记类型 0 不限, 1 视频笔记, 2 普通笔记
        :param note_time 笔记时间 0 不限, 1 一天内, 2 一周内天, 3 半年内
        :param note_range 笔记范围 0 不限, 1 已看过, 2 未看过, 3 已关注
        :param pos_distance 位置距离 0 不限, 1 同城, 2 附近 指定这个必须要指定 geo
        返回搜索的结果
        """
        note_list = []
        try:
            success, msg, notes = self.xhs_apis.search_some_note(
                query,
                require_num,
                cookies_str,
                sort_type_choice,
                note_type,
                note_time,
                note_range,
                pos_distance,
                geo,
                proxies,
            )
            if success:
                notes = list(filter(lambda x: x["model_type"] == "note", notes))
                logger.info(f"搜索关键词 {query} 笔记数量: {len(notes)}")
                for note in notes:
                    note_url = f"https://www.xiaohongshu.com/explore/{note['id']}?xsec_token={note['xsec_token']}"
                    note_list.append(note_url)
            if save_choice == "all" or save_choice == "excel":
                excel_name = query
            self.spider_some_note(
                note_list, cookies_str, base_path, save_choice, excel_name, proxies
            )
        except Exception as e:
            success = False
            msg = e
        logger.info(f"搜索关键词 {query} 笔记: {success}, msg: {msg}")
        return note_list, success, msg


if __name__ == "__main__":
    """
    此文件为爬虫的入口文件，可以直接运行
    apis/xhs_pc_apis.py 为爬虫的api文件，包含小红书的全部数据接口，可以继续封装
    apis/xhs_creator_apis.py 为小红书创作者中心的api文件
    感谢star和follow
    """

    cookies_str, base_path = init()
    data_spider = Data_Spider()
    """
        save_choice: all: 保存所有的信息, media: 保存视频和图片（media-video只下载视频, media-image只下载图片，media都下载）, excel: 保存到excel
        save_choice 为 excel 或者 all 时，excel_name 不能为空
    """

    # # 1 爬取列表的所有笔记信息 笔记链接 如下所示 注意此url会过期！
    # notes = [
    #     r"https://www.xiaohongshu.com/explore/683fe17f0000000023017c6a?xsec_token=ABBr_cMzallQeLyKSRdPk9fwzA0torkbT_ubuQP1ayvKA=&xsec_source=pc_user",
    # ]
    # data_spider.spider_some_note(notes, cookies_str, base_path, "all", "test")

    # 2 爬取用户的所有笔记信息 用户链接 如下所示 注意此url会过期！
    # user_url = "https://www.xiaohongshu.com/user/profile/64c3f392000000002b009e45?xsec_token=AB-GhAToFu07JwNk_AMICHnp7bSTjVz2beVIDBwSyPwvM=&xsec_source=pc_feed"

    # 还是叫吴富贵
    # user_url = "https://www.xiaohongshu.com/user/profile/5b6150c56b58b741e26b8c7f?xsec_token=ABRa5SCByPq5GsDszjapnolgnWkudq_y4tDNX-cKvOeZs%3D&xsec_source=pc_feed"

    # data_spider.spider_user_all_note(
    #     user_url, cookies_str, base_path, "excel", excel_name="xhs_user_notes"
    # )
    # data_spider.spider_user_all_note_list(
    # user_url, cookies_str, base_path, excel_name="xhs_user_notes_json"
    # )
    data_spider.spider_some_note_custom(cookies_str, base_path, download_num=None)

    # # 3 搜索指定关键词的笔记
    # query = "榴莲"
    # query_num = 10
    # sort_type_choice = 0  # 0 综合排序, 1 最新, 2 最多点赞, 3 最多评论, 4 最多收藏
    # note_type = 0  # 0 不限, 1 视频笔记, 2 普通笔记
    # note_time = 0  # 0 不限, 1 一天内, 2 一周内天, 3 半年内
    # note_range = 0  # 0 不限, 1 已看过, 2 未看过, 3 已关注
    # pos_distance = 0  # 0 不限, 1 同城, 2 附近 指定这个1或2必须要指定 geo
    # # geo = {
    # #     # 经纬度
    # #     "latitude": 39.9725,
    # #     "longitude": 116.4207
    # # }
    # data_spider.spider_some_search_note(
    #     query,
    #     query_num,
    #     cookies_str,
    #     base_path,
    #     "all",
    #     sort_type_choice,
    #     note_type,
    #     note_time,
    #     note_range,
    #     pos_distance,
    #     geo=None,
    # )

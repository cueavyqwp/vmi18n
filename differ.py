import zipfile
import pathlib
import shutil
import sys
import os

__version__ = "0.2.2"
vmversion = "26.5.0.25993741"


def vmsg_load(path: str) -> dict[str, str]:
    """
    加载.vmsg文件
    """
    ret: dict[str, str] = {}
    if not os.path.isfile(path):
        raise FileNotFoundError("文件不存在")
    with open(path, "r", encoding="utf-8") as fp:
        for line in fp.readlines():
            # 跳过空行
            if "=" not in line:
                continue
            # 忽略注释
            key, _, value = line.partition("#")[0].partition("=")
            # value还带着引号, 但无所谓
            key = key.rstrip()
            value = value.lstrip()
            ret[key] = value
    return ret


def vmsg_save(data: dict[str, str], path: str) -> None:
    """
    保存.vmsg文件
    """
    with open(path, "w", encoding="utf-8") as fp:
        for key, value in data.items():
            # 无所谓的纠错
            if len(value) < 2 or not value.startswith('"'):
                value = f'"{value}"'
            fp.write(f"{key} = {value}")


if __name__ == "__main__":
    # 以脚本目录为工作目录
    os.chdir(os.path.dirname(__file__))

    # 完整性检查
    isok = True
    for path in ("base/vmware.vmsg", "base/vmware-ja.vmsg", "current/vmware.vmsg"):
        if not os.path.isfile(path):
            isok = False
            print(f"未找到文件: {path}")
    if not isok:
        print("请补齐文件后重试")
        exit(1)

    # 替换目录
    if not os.path.isdir("replace"):
        print("替换目录缺失")
        exit(1)
    elif not os.path.isfile("replace/vmware.vmsg"):
        with open("replace/vmware.vmsg", "w", encoding="utf-8"):
            pass

    # 清理输出目录
    if os.path.exists("dist"):
        # 存在为空不用触发清理
        if os.listdir("dist"):
            # 清空dist文件夹内文件
            try:
                for name in os.listdir("dist"):
                    path = os.path.join("dist", name)
                    if os.path.isdir(path):
                        shutil.rmtree(path)
                    else:
                        os.remove(path)
            except Exception as error:
                print(f"试图清除时发生报错: {error}\n请尝试手动清空并重新运行脚本")
                exit(1)
    else:
        os.mkdir("dist")

    # 文件加载
    data_base_cn = vmsg_load("base/vmware.vmsg")
    data_base_ja = vmsg_load("base/vmware-ja.vmsg")
    data_current = vmsg_load("current/vmware.vmsg")
    data_replace = vmsg_load("replace/vmware.vmsg")
    data_differ: dict[str, str] = {}
    data_final: dict[str, str] = {}

    # 差异对比
    missing = 0
    for key, value in data_current.items():
        # 比对键与值
        if (
            key not in data_base_cn
            or key not in data_base_ja
            or data_base_ja[key] != value
        ):
            data_differ[key] = value
            # 本地化不全
            if key not in data_replace:
                missing += 1
        else:
            # 沿用旧有翻译
            data_final[key] = data_base_cn[key]
    vmsg_save(data_differ, "differ.vmsg")
    print(f"已将差异文件保存至: `differ.vmsg`")

    # 翻译不全
    if missing and "-force" not in sys.argv:
        print(f"简体中文本地化不全(缺失: {missing}条)")
        if "y" not in input("是否继续生成\n[y/N]>").lower():
            exit(2)

    # 合并翻译
    data_final |= data_replace
    print("已合并翻译")
    print(f"共{len(data_final)}条翻译")
    if len(data_final) > len(data_current):
        print("提醒: 补丁翻译数多于现有官方翻译")

    # 补丁生成
    print("开始生成补丁...")
    os.mkdir("dist/zh_CN")

    vmsg_save(data_final, "dist/zh_CN/vmware.vmsg")
    print("已将新的翻译生成至: 'dist/vmware.vmsg'")

    shutil.copytree("replace/initool", "dist/initool")
    print("已将initool复制至: `dist/initool`")

    with open("dist/安装汉化.bat", "w", encoding="utf-8") as fp_dst:
        with open("replace/安装汉化.bat", "r", encoding="utf-8") as fp_src:
            fp_dst.write(
                fp_src.read()
                .replace("${VERSION}", __version__)
                .replace("${VMVERSION}", vmversion)
            )
    print("已将安装脚本复制至: `dist/安装汉化.bat`")

    shutil.copyfile("replace/vmappsdk-zh_CN.dll", "dist/zh_CN/vmappsdk-zh_CN.dll")
    shutil.copyfile("replace/vmui-zh_CN.dll", "dist/zh_CN/vmui-zh_CN.dll")
    print(
        "已将dll文件复制至: `dist/zh_CN/vmappsdk-zh_CN.dll` 与 `dist/zh_CN/vmui-zh_CN.dll`"
    )

    dist = f"vmi18n-v{__version__}.zip"
    with zipfile.ZipFile(
        dist,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as zp:
        for dirpath, _, filenames in os.walk("dist"):
            for file in filenames:
                path = os.path.join(dirpath, file)
                zp.write(path, os.path.join(*pathlib.Path(path).parts[1:]))
    shutil.move(dist, f"dist/{dist}")
    print(f"已打包为压缩文件至: `dist/{dist}`")

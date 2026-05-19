using UnityEngine;

[CreateAssetMenu(fileName = "NewDisciple", menuName = "ZongMen/Create Disciple")]
public class DiscipleTemplate : ScriptableObject
{
    [Header("=== 身份信息 ===")]
    public int id;
    public string discipleName;
    public int age;
    public int lifespan;
    public Gender gender;
    [TextArea]
    public string description;

    [Header("=== 先天资质 ===")]
    [Range(1, 10)]
    public int spiritualRoot = 1;
    [Range(0, 100)]
    public int comprehension = 50;
    [Range(0, 100)]
    public int luck = 50;
    [Range(0, 100)]
    public int charisma = 50;
    public TraitType trait;

    [Header("=== 动态状态 ===")]
    public RealmRank rank;
    public float experience;
    [Range(0f, 100f)]
    public float hunger = 100f;
    [Range(0f, 100f)]
    public float stamina = 100f;
    [Range(0f, 100f)]
    public float mood = 100f;
    [Range(0f, 100f)]
    public float burden = 0f;
    [Range(0f, 100f)]
    public float injury = 0f;

    [Header("=== 战斗数值 ===")]
    public float maxHP = 5000f;
    public float currentHP;
    public float maxMP = 5000f;
    public float currentMP;
    public float attack = 100f;
    public float defense = 100f;
    public float moveSpeed = 100f;
    public float gatheringRate = 100f;

    [Header("=== 视觉 ===")]
    public Sprite portrait;
}

public enum Gender
{
    Male,
    Female
}

public enum RealmRank
{
    凡人 = 1,
    练气期 = 2,
    筑基期 = 3,
    金丹期 = 4,
    元婴期 = 5,
    化神期 = 6,
    炼虚期 = 7,
    合体期 = 8,
    大乘期 = 9,
    渡劫期 = 10
}

public enum TraitType
{
    无,
    天灵根,
    变异灵根,
    双灵根,
    单灵根
}

# Kiểm tra số dòng khớp từng khóa trước khi dùng association

> Cardinality là một lời khẳng định về quan hệ dữ liệu, không phải thao tác làm sạch dữ liệu. Trước khi dùng trường của association để phân nhóm, lọc hay đối chiếu số tiền SAP, hãy chứng minh với từng khóa dòng nguồn rằng có bao nhiêu dòng đích thực sự khớp theo đúng điều kiện và ngữ cảnh sử dụng.

## Mục tiêu học tập

- Xác định grain và khóa đầy đủ của phía nguồn, phía đích và kết quả mong muốn khi sử dụng association.
- Lập phân bố số đối tác khớp `0`, `1`, `>1` cho từng khóa dòng nguồn, không nhầm với số dòng theo khóa nghiệp vụ chung.
- Phân biệt khai báo cardinality, điều kiện `ON`, bộ lọc path và bằng chứng dữ liệu quan sát được.
- Chứng minh tác động của thiếu đối tác hoặc nhiều đối tác lên tập khóa, số dòng và số tiền có dấu.
- Bàn giao quyết định sử dụng, giữ ngoại lệ hay chặn association kèm ca thử theo ngôn ngữ, hiệu lực, quyền và thay đổi dữ liệu.

## 1. Association cần một hợp đồng dữ liệu trước khi cần một nhãn cardinality

Trong CDS, một association diễn tả quan hệ từ dữ liệu nguồn tới một entity đích. Khi tiêu thụ trường đích qua path expression, một phép join có thể được hình thành. Chỉ khai báo hoặc công bố association không có nghĩa mọi truy vấn đều đã đọc và kiểm chứng dữ liệu đích; vì vậy một preview chỉ có trường nguồn chưa đủ làm bằng chứng cho đường tiêu thụ có text hay thuộc tính từ đích. [SAP — Associations and Joins](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-associations-and-joins).

Bài học xét association dùng để **làm giàu thuộc tính cho dòng doanh thu**, không thay đổi grain của số tiền. Ta muốn mỗi dòng nguồn vẫn là một dòng, có thêm một nhãn phù hợp hoặc một ngoại lệ thiếu nhãn. Đây chỉ là một hợp đồng. Association tới danh sách giao hàng, đối tác hoặc các phiên bản có thể là quan hệ nhiều hợp lệ và phải có thiết kế khác.

| Câu hỏi phải chốt | Ví dụ của một hồ sơ đủ dùng | Nếu bỏ qua |
|---|---|---|
| Một dòng nguồn là gì? | Một dòng doanh thu FI đã chọn theo ledger, tài khoản, kỳ và loại tiền | Đếm hóa đơn nhưng cộng tiền ở grain hạch toán |
| Khóa nguồn là gì? | Tuple hệ nguồn, client, company code, năm tài chính, số chứng từ, dòng; thêm thành phần theo khóa entity thực tế | Hai dòng hợp lệ bị coi là một |
| Một dòng đích là gì? | Một nhãn theo công ty, sản phẩm, ngôn ngữ và khoảng hiệu lực trong ví dụ tùy biến | Lấy lịch sử và các ngôn ngữ làm nhiều bản hiện hành |
| Điều kiện khớp là gì? | Đúng ngữ cảnh nguồn, công ty, mã, ngôn ngữ và ngày tham chiếu | Cùng mã nhưng sai công ty hoặc sai thời điểm |
| Thiếu đối tác xử lý thế nào? | Giữ fact, đánh dấu chưa có nhãn nếu thuộc tính là tùy chọn | Inner join âm thầm loại doanh thu |
| Nhiều đối tác xử lý thế nào? | Chặn đường dùng nhãn cho đến khi giải thích và xử lý quan hệ | Một số tiền được cộng nhiều lần |
| Mốc và quyền của phép kiểm là gì? | Dữ liệu R1, tập nguồn đã cố định, tài khoản QA được duyệt | “Không có đối tác” thực ra do bị chặn quyền |

Không mặc định company code thuộc khóa của mọi master SAP. Trường nào cần đưa vào quan hệ phụ thuộc đúng entity và ngữ nghĩa của nó. Ví dụ trong bài dùng một bảng nhãn tùy biến có phạm vi công ty được tuyên bố rõ, không mô tả cấu trúc chuẩn của Product Text trong SAP.

## 2. Đọc cardinality như một cam kết, không như lệnh chọn một dòng

### 2.1. Số đối tác thực tế là kết quả của cả điều kiện

Với một dòng nguồn `f`, đặt:

```text
M(f) = tập dòng đích thỏa toàn bộ điều kiện quan hệ và bộ lọc dùng thực tế
m(f) = số phần tử của M(f)

0 đối tác: chưa có dòng đích phù hợp trong ngữ cảnh được kiểm
1 đối tác: một dòng đích phù hợp trong ngữ cảnh được kiểm
>1 đối tác: quan hệ nhiều hoặc điều kiện/dữ liệu đang mơ hồ
```

`m(f)` không phải số dòng có cùng Product trong toàn bảng đích. Hai dòng cùng Product khác ngôn ngữ có thể hoàn toàn hợp lệ; hai phiên bản cùng ngôn ngữ cũng hợp lệ nếu khoảng hiệu lực không chồng tại ngày đang dùng. Phải đếm theo **đúng điều kiện sử dụng** rồi mới kết luận.

Trong ký hiệu target cardinality dạng số thường gặp của ABAP CDS, `[0..1]` mô tả không quá một đối tác và cho phép không có; `[1..1]` mô tả đúng một; `[0..*]` cho phép nhiều và có thể không có. Các release mới còn có dạng chữ thể hiện cả phía nguồn và phía đích. Đọc tài liệu đúng loại CDS và release, không chuyển cú pháp ABAP CDS sang SAP HANA CDS chỉ vì cùng tên CDS. [SAP — CDS View Entity, Cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-cardinality), [SAP — ABAP CDS in Release 7.58](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-in-abap-release-7-58).

### 2.2. Ba phát biểu khác nhau phải được ghi riêng

| Phát biểu | Dựa vào đâu? | Chưa chứng minh điều gì? |
|---|---|---|
| Model khai báo quan hệ tối đa một | DDL hoặc metadata của entity đúng release | Dữ liệu không bao giờ có hai đối tác |
| Phép kiểm R1 không thấy dòng có `m>1` | Tập nguồn, predicate, quyền và snapshot của R1 | Mọi thời điểm tương lai và mọi đường tiêu thụ đều đúng |
| Nghiệp vụ yêu cầu mỗi dòng bắt buộc có nhãn | Chủ dữ liệu và hợp đồng đầu ra | Dữ liệu đã đạt yêu cầu đó |

Không sửa `[0..*]` thành `[0..1]` để “chặn nhân dòng”. Nếu hai dòng đích đang khớp, thay khai báo không xác định bản nào là bản đúng và không sửa dữ liệu. Tương tự, khai báo `key` trong CDS không thay cho kiểm chứng duy nhất của dữ liệu mà đường tiêu thụ trả về.

Nếu quan hệ thực sự nhiều, phải quyết định đầu ra có chuyển grain sang `dòng nguồn × đối tác` hay không. Không được giữ nhãn “mỗi dòng nguồn” rồi cộng số tiền nguồn trên mọi hàng mở rộng. Các hướng hợp lệ gồm tách tập quan hệ cho drill, tổng hợp có quy tắc hoặc phân bổ đã được phê duyệt; mỗi hướng cần một phép đối chiếu riêng.

### 2.3. Cần kiểm cả phía ngược khi hợp đồng có yêu cầu

Hai fact có thể cùng liên kết một dòng master. Đó thường là nhiều nguồn tới một đích, không phải lỗi trùng master. Nếu một thiết kế khai báo thêm phía nguồn là `one` hoặc `exact one`, cần kiểm số dòng nguồn khớp từng dòng đích nữa. Bằng chứng “mỗi fact chỉ có một text” chỉ nói về target cardinality, không chứng minh phía ngược là một.

## 3. Thiết kế phép đo không che dòng không khớp

### 3.1. Bắt đầu bằng tính duy nhất của nguồn

Trước khi đếm đối tác, kiểm nguồn đã đúng grain và khóa chưa:

1. Chọn chính xác entity, projection và phạm vi nghiệp vụ cần đối chiếu.
2. Kiểm số dòng so với số khóa nguồn phân biệt theo tuple đầy đủ.
3. Tách bản giao lại cùng khóa/phiên bản khỏi hai dòng chứng từ hợp lệ.
4. Chốt dấu, currency role, đơn vị, ledger và ngày tham chiếu.
5. Giữ danh sách khóa nguồn làm baseline, kể cả dòng âm và cặp có tổng bằng không.

Nếu nguồn đã có hai hàng cho cùng khóa, phép group sau join có thể làm ta kết luận sai “hai đối tác” dù thực chất hai bản nguồn cùng gặp một đích. Không sửa nhầm association trước khi giải thích được sự trùng ở nguồn.

### 3.2. Đếm dòng đích bằng dấu hiệu không-null của đích

Dùng left join phục vụ chẩn đoán để giữ dòng nguồn không có đối tác. Sau đó đếm một trường định danh đích được bảo đảm không-null trên bản ghi thật, chẳng hạn `LabelId` của bảng minh họa. `COUNT(*)` sẽ đếm cả hàng null-extended của left join, khiến trường hợp `m=0` bị báo thành một. `COUNT(DISTINCT Text)` cũng không đo số dòng: hai bản ghi khác khóa nhưng cùng chữ vẫn là hai đối tác.

SQL dưới đây mô tả phép kiểm trên các tập đã được cấp quyền và cố định snapshot. Tên bảng/cột là mô hình học tập, không phải tên CDS chuẩn, không phải đoạn chạy trực tiếp trên mọi SAP tenant. Việc đọc dữ liệu thật phải qua công cụ/đối tượng được cho phép và tôn trọng hợp đồng truy cập.

```sql
WITH MatchCount AS (
    SELECT
        f.SourceSystem,
        f.Client,
        f.CompanyCode,
        f.FiscalYear,
        f.AccountingDocument,
        f.AccountingDocumentItem,
        COUNT(t.LabelId) AS MatchCount
    FROM FactScoped AS f
    LEFT JOIN LabelSnapshot AS t
      ON  t.SourceSystem = f.SourceSystem
      AND t.Client       = f.Client
      AND t.CompanyCode  = f.CompanyCode
      AND t.Product      = f.Product
      AND t.Language     = 'VI'
      AND t.ValidFrom   <= f.ReferenceDate
      AND t.ValidTo     >= f.ReferenceDate
    GROUP BY
        f.SourceSystem, f.Client, f.CompanyCode, f.FiscalYear,
        f.AccountingDocument, f.AccountingDocumentItem
)
SELECT *
FROM MatchCount
WHERE MatchCount <> 1;
```

Phép kiểm `<>1` trả cả thiếu và nhiều. Nếu hợp đồng cho phép thiếu, `0` được ghi vào hàng đợi ngoại lệ hoặc nhóm chưa có nhãn; `>1` vẫn cần xử lý trước khi dùng một thuộc tính đơn. Nếu hợp đồng bắt buộc đầy đủ, cả hai nhóm đều chặn nghiệm thu.

Không đặt `t.Language='VI'` vào `WHERE` của truy vấn chẩn đoán này rồi mong tiếp tục thấy nguồn không khớp. Với mô hình left join đơn giản, điều kiện đó loại hàng có đích null. Cần phân biệt điều kiện quan hệ, phạm vi đích hợp lệ và bộ lọc làm hẹp đầu ra nguồn. Một yêu cầu cố ý chỉ lấy fact đã có nhãn là hợp đồng khác, phải lượng hóa phần bị loại.

### 3.3. Lập phân bố, danh sách chi tiết và ảnh hưởng tiền

| Chỉ số | Ý nghĩa | Cần đi kèm |
|---|---|---|
| `N0` | Số khóa nguồn có `m=0` | Khóa, giá trị nguồn và lý do thiếu |
| `N1` | Số khóa nguồn có `m=1` | Một đối tác cụ thể cho mỗi khóa |
| `Nmulti` | Số khóa nguồn có `m>1` | Danh sách toàn bộ đối tác và khác biệt của chúng |
| `MaxMatch` | Số đối tác lớn nhất quan sát | Khóa gây ra mức lớn nhất |
| Tiền tại nhóm thiếu/nhiều | Mức ảnh hưởng tiềm tàng | Dấu và currency, không cộng lẫn loại tiền |
| Khóa nguồn sau tiêu thụ | Mất, thêm hoặc lặp bao nhiêu lần | So với baseline, không chỉ so tổng |

Chỉ lấy một con số “tỷ lệ khớp 99%” che mức độ nghiêm trọng. Một khóa bị lặp có thể mang số tiền lớn; hai khóa cộng bằng không có thể làm tổng vẫn đúng dù lịch sử sai. Không cộng cột số tiền của bảng đã fanout để ước lượng ảnh hưởng rồi coi đó là số nguồn.

## 4. Quy trình trước khi đưa association vào báo cáo

```mermaid
flowchart TD
    A["Chốt source, grain và khóa đầy đủ"] --> B["Cố định snapshot, scope và danh tính kiểm"]
    B --> C["Xác minh nguồn không trùng khóa"]
    C --> D["Ghi ON và mọi filter được tiêu thụ"]
    D --> E["Đếm đối tác cho từng khóa nguồn"]
    E --> F["Tách nhóm 0, 1 và nhiều"]
    F --> G["Giải thích thiếu, hiệu lực và quan hệ nhiều"]
    G --> H["Chọn giữ ngoại lệ, sửa nguồn hoặc đổi mô hình"]
    H --> I["Thử projection nguồn và trường đích"]
    I --> J["So khóa, số dòng, tiền và phạm vi quyền"]
    J --> K["Ghi bằng chứng và điều kiện kiểm lại"]
```

Bốn phép thử tiêu thụ tối thiểu:

- Q0 chỉ đọc khóa và measure nguồn để chốt baseline.
- Q1 thêm đúng trường đích sẽ đưa lên báo cáo; so sự lặp theo khóa nguồn.
- Q2 phân nhóm/lọc theo thuộc tính đích theo yêu cầu thực; ghi phần nguồn bị loại hoặc chuyển nhóm.
- Q3 chạy ở danh tính sử dụng được duyệt, so với tập tham chiếu riêng của danh tính đó.

Không yêu cầu mọi Q đều phải cùng số dòng khi đầu ra chủ ý đổi grain hoặc filter. Điều phải khớp là kết quả mong đợi được thiết kế trước. Với hợp đồng làm giàu tùy chọn của bài, Q1 không được làm mất/lặp fact hoặc đổi tổng tiền.

SAP HANA có thể tận dụng khai báo cardinality để tối ưu và loại bớt phần join trong những điều kiện cụ thể. Tài liệu của SAP cảnh báo cardinality sai có thể tạo kết quả không nhất quán, kể cả khác nhau khi yêu cầu trường ở hai phía. Đây là lý do thử thêm field đích, không phải lời khẳng định mọi CDS đều luôn bị join pruning. [SAP — Prerequisites for Pruning Join Columns](https://help.sap.com/docs/SAP_HANA_PLATFORM/9de0171a6027400bb3b9bee385222eff/37f9b240692f4e0e87c2e7d91387a0c1.html), [SAP — Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/HANA_CLOUD_DATABASE/4466fb5b5e3f4388a00b44aad5a4bffa/8f2711b81f9546dea8fde68b42042463.html).

## 5. Sản phẩm mẫu: số tiền 180 nhưng quan hệ chưa được chấp nhận

### 5.1. Baseline và hợp đồng

Mọi dữ kiện ở mục này là giả lập. Fact thuộc hệ `S1`, client `100`, cùng ledger và currency role đã chọn; số tiền là **triệu VND**, đã chuẩn hóa theo quy tắc doanh thu. Sáu dòng đều có ngày tham chiếu 20/11/2026. `F1`–`F6` chỉ là nhãn viết gọn cho khóa dòng đầy đủ, không được dùng thay tuple trong triển khai.

| Nhãn khóa nguồn | Công ty | Sản phẩm | Doanh thu có dấu | Diễn giải |
|---|---|---|---:|---|
| F1 | A | P01 | +100 | Hóa đơn gốc |
| F2 | A | P01 | −100 | Dòng đảo của F1, là fact độc lập |
| F3 | A | P02 | +90 | Hóa đơn thay thế |
| F4 | A | P03 | −10 | Giảm doanh thu |
| F5 | B | P01 | +80 | Giao dịch của B, không phải nhận lại F1 |
| F6 | B | P04 | +20 | Giao dịch khác của B |
| **Tổng** | **A và B** | | **180** | **Sáu dòng, sáu khóa** |

Đối chiếu nguồn: A=`100−100+90−10=80`; B=`80+20=100`. F1/F2 có net 0 nhưng phải giữ đủ hai khóa.

Bảng tùy biến `LabelSnapshot` có grain “một phiên bản nhãn theo hệ/client/công ty/sản phẩm/ngôn ngữ/khoảng hiệu lực”. `LabelId` là định danh bản ghi không-null. Đây không phải entity Product Text chuẩn của SAP.

| LabelId | Hệ/client | Công ty | Product | Language | ValidFrom | ValidTo | Nhãn |
|---|---|---|---|---|---|---|---|
| T1 | S1/100 | A | P01 | VI | 01/01/2026 | 31/12/2026 | Nhãn A-P01 |
| T2 | S1/100 | A | P01 | EN | 01/01/2026 | 31/12/2026 | Label A-P01 |
| T3 | S1/100 | B | P01 | VI | 01/01/2026 | 31/12/2026 | Nhãn B-P01 |
| T4 | S1/100 | A | P02 | VI | 01/01/2026 | 31/12/2026 | Nhãn P02 cũ |
| T5 | S1/100 | A | P02 | VI | 15/11/2026 | 31/12/2026 | Nhãn P02 mới |
| T6 | S1/100 | A | P03 | VI | 01/01/2026 | 31/10/2026 | Nhãn P03 hết hiệu lực |
| T7 | S1/100 | B | P04 | VI | 01/01/2026 | 31/12/2026 | Nhãn B-P04 |
| T8 | S2/100 | A | P01 | VI | 01/01/2026 | 31/12/2026 | Nhãn từ nguồn khác |

Đầu ra được yêu cầu giữ grain nguồn. Nhãn là thuộc tính tùy chọn: thiếu nhãn được phép nếu giữ fact, hiển thị trạng thái chưa có nhãn và đưa vào danh sách chất lượng. Hai nhãn cùng phù hợp không được tự chọn. Ngày hiệu lực trong ví dụ bao gồm cả hai đầu; hệ thật có thể dùng khoảng nửa mở và phải quy đổi nhất quán.

### 5.2. Đếm theo predicate thật

Nếu chỉ nối theo Product, P01 gặp T1/T2/T3/T8. Đây là bốn dòng khác nhau, không phải bốn nhãn đúng cho mọi fact P01. Khi dùng đủ điều kiện của mục 3, F3 vẫn gặp T4 và T5 chồng hiệu lực; F4 không gặp T6 vì đã hết hạn.

| Khóa | `m` chỉ Product | `m` đúng source/client/company/VI/ngày | Đối tác đúng phạm vi | Kết luận |
|---|---:|---:|---|---|
| F1 | 4 | 1 | T1 | Không được lấy EN, công ty B hay S2 |
| F2 | 4 | 1 | T1 | Phải giữ dòng đảo âm |
| F3 | 2 | 2 | T4, T5 | BLOCKER nhãn chồng hiệu lực |
| F4 | 1 | 0 | Không có | Thiếu nhãn hợp lệ, không được dùng T6 đã hết hạn |
| F5 | 4 | 1 | T3 | Giữ công ty B |
| F6 | 1 | 1 | T7 | Khớp một |

Phân bố theo predicate đầy đủ: `N0=1`, `N1=4`, `Nmulti=1`, `MaxMatch=2`. Số khóa trong ba nhóm phải cộng thành 6. Không group chỉ theo Product rồi gọi đó là kiểm từng fact: P01 có ba fact ở hai công ty, trong đó hai dòng là cặp đảo.

### 5.3. Tác động nếu tiêu thụ ngay

Bảng dưới mô tả phép join chẩn đoán thông thường trên fixture, không mô phỏng mọi kế hoạch tối ưu của một CDS khai báo sai. Số dòng left join cho mỗi fact là `max(1,m)`; inner join là `m`. Mỗi hàng sao chép nguyên số tiền của fact, vì chưa có quy tắc phân bổ.

| Cách tiêu thụ | Dòng kết quả | A | B | Tổng | Quyết định |
|---|---:|---:|---:|---:|---|
| Baseline nguồn | 6 | 80 | 100 | 180 | Số kiểm soát |
| Left join chỉ Product | 16 | 170 | 340 | 510 | Sai ngữ cảnh và fanout |
| Left join đủ scope nhưng giữ T4/T5 chồng | 7 | 170 | 100 | 270 | F3 bị cộng thêm 90 |
| Inner join đủ scope nhưng giữ chồng | 6 | 180 | 100 | 280 | F3 lặp, F4 âm bị mất; cùng 6 dòng vẫn sai |
| Sau xử lý chồng, left join giữ thiếu nhãn | 6 | 80 | 100 | 180 | Đạt hợp đồng nhãn tùy chọn nếu các kiểm khác đạt |

Nhánh inner join minh họa vì sao so số dòng trước/sau thôi không đủ: mất một dòng và thêm một dòng có thể bù về số lượng. Phải so **từng khóa xuất hiện bao nhiêu lần** và dấu tiền của từng dòng.

### 5.4. Quyết định sửa và đầu ra hoàn chỉnh

Chủ nhãn xác nhận T5 là bản có hiệu lực từ 15/11, T4 phải kết thúc 14/11. Việc sửa nguồn nhãn phải do người có quyền thực hiện theo quy trình; bài học không cấp quyền sửa master hay giả định một dòng “mới nhất” luôn đúng. Chạy lại cùng ngày 20/11 cho F3 chỉ còn T5.

T6 không được tự gia hạn. Theo hợp đồng tùy chọn, F4 vẫn được giữ với nhãn null/trạng thái `NO_VALID_LABEL`. Sau sửa chồng, `N0=1`, `N1=5`, `Nmulti=0`; kết quả dự kiến:

| Khóa | Công ty | Doanh thu | LabelId | Trạng thái thuộc tính |
|---|---|---:|---|---|
| F1 | A | +100 | T1 | MATCHED |
| F2 | A | −100 | T1 | MATCHED |
| F3 | A | +90 | T5 | MATCHED |
| F4 | A | −10 | null | NO_VALID_LABEL |
| F5 | B | +80 | T3 | MATCHED |
| F6 | B | +20 | T7 | MATCHED |

Hồ sơ quyết định bàn giao:

| Mục | Nội dung chốt cho fixture |
|---|---|
| Mục đích association | Làm giàu một nhãn tùy chọn, không tạo fact mới |
| Target cardinality đề xuất sau sửa | Tối đa một, cho phép thiếu; cú pháp dùng theo CDS/release được xác minh |
| Predicate | Đủ hệ/client/công ty/Product/VI và ngày hiệu lực của từng fact |
| Ngoại lệ được chấp nhận | F4 thiếu nhãn, số tiền −10 vẫn nằm trong A = 80 và tổng 180 |
| Điều kiện chặn | Bất kỳ fact nào có nhiều nhãn phù hợp; khóa nguồn lặp/mất; tiền sai |
| Bằng chứng | Baseline 6 khóa, bảng `m`, chi tiết đối tác, Q0/Q1/Q2, kết quả theo người thử |
| Người xác nhận | Chủ chỉ tiêu chấp nhận số; chủ nhãn chấp nhận hiệu lực; nhóm CDS xác nhận predicate/projection |
| Phạm vi kết luận | R1, phạm vi hai công ty và ngôn ngữ VI; không khẳng định mọi ngôn ngữ/ngày đều đã qua |

Ba quyết định thiết kế quan trọng:

1. **Bám khóa fact thay vì chữ nhãn.** T4/T5 có thể cùng chữ vẫn là hai đối tác. Cặp F1/F2 có net 0 vẫn là hai fact cần truy vết.
2. **Tách đầy đủ khỏi duy nhất.** F4 thiếu không làm số tiền biến mất; F3 nhiều không được hợp thức hóa bằng cardinality thấp hơn. Nếu nhãn trở thành điều kiện pháp lý/nghiệp vụ bắt buộc, quyết định chấp nhận F4 phải được xét lại.
3. **Dùng ngày của hợp đồng, không ngày hôm nay.** Đổi sang nhãn hiện hành có thể là yêu cầu tái trình bày khác. Phải lưu rõ và không gắn kết quả mới vào báo cáo lịch sử cũ.

### 5.5. Ngoại lệ độc lập: tổng và subtotal vẫn đúng khi bị nhân dòng

Bắt đầu lại từ bản nhãn đã sửa, giữ F4 không khớp như trên. Giả sử thêm một bản nhãn VI trùng hiệu lực cho A/P01. F1/F2 đều có hai đối tác. Kết quả left join có 8 dòng nhưng A=`2×100−2×100+90−10=80`, B=100, tổng 180.

Tổng và subtotal cùng đúng vẫn không đạt: hai fact bị nhân, lịch sử đóng góp và danh sách chứng từ sai. Tập khóa phân biệt vẫn 6 nên chỉ kiểm `COUNT(DISTINCT SourceKey)=6` cũng chưa đủ; cần phân bố số lần xuất hiện, tổng số hàng và các đối tác khớp. Đây là ca hồi quy bắt buộc khi dữ liệu có cặp đảo/net-zero.

## 6. Kiểm cả đường tiêu thụ, quyền và vòng đời dữ liệu

### 6.1. Filter association không tự chứng minh tối đa một

SAP mô tả filter của path expression như một phần điều kiện join và cho phép nó làm thay đổi phạm vi khớp. Ví dụ lọc một ngôn ngữ có thể giảm nhiều text xuống một, nhưng vẫn phải kiểm trùng cùng ngôn ngữ và các điều kiện khác. Một khai báo cardinality cho path không thay việc chứng minh kết quả lọc. [SAP — Using Associations](https://help.sap.com/docs/abap-cloud/abap-data-models/using-associations?locale=en-US), [SAP — Path Expression Cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-path-expr-cardinality).

Trong fixture, thêm `Language='VI'` nhưng thiếu công ty và nguồn vẫn cho P01 nhiều đối tác. Thêm công ty nhưng bỏ hiệu lực vẫn khiến P02 gặp lịch sử. Điều kiện đúng là cả hợp đồng, không một “filter chữa mọi lỗi”.

### 6.2. Không kết luận thiếu từ một preview bị hạn chế

Một người dùng chỉ có công ty A phải được đối chiếu với F1–F4 và số 80, không dùng số 180 của tài khoản QA toàn phạm vi. Người không có quyền đọc master có thể không đủ khả năng kiểm sự đầy đủ quan hệ. Hãy phân biệt:

- Fact không được phép xem: không thuộc tập tham chiếu của người đó.
- Fact được xem nhưng không có nhãn hợp lệ: ngoại lệ chất lượng hoặc phạm vi nhãn.
- Chưa đủ quyền/công cụ xác minh target: trạng thái chưa kiểm chứng, không tự gán `m=0` như sự thật toàn hệ thống.

Quyền tại entity gốc, projection, analytical query hoặc đường remote không được suy ra là tương đương chỉ vì cùng tên association. Người kiểm phải ghi đúng đường truy cập và vai trò; không nới quyền để buộc hai màn hình có cùng kết quả.

### 6.3. Nhiều association có thể khuếch đại nhau

Nếu một fact gặp 2 nhãn và 3 dòng phân loại độc lập, việc trải cả hai phía trong cùng kết quả có thể tạo 6 tổ hợp. Kiểm từng đường riêng là cần nhưng chưa đủ cho đường tiêu thụ kết hợp. Với grain fact cần giữ, phải có thiết kế ngăn tổ hợp ngoài ý muốn hoặc đầu ra quan hệ riêng; không sửa bằng `SUM(DISTINCT Amount)` vì hai fact hợp lệ có thể cùng số tiền.

### 6.4. Kiểm lại khi dữ liệu hoặc mô hình đổi

Cardinality đúng ở R1 không phải bảo hành mãi mãi. Bổ sung ngôn ngữ, nhập master trễ, thay khoảng hiệu lực, ghép thêm hệ nguồn, đổi source projection hay đưa trường đích lên SAC đều có thể làm điều kiện sử dụng thay đổi. Tài liệu SAP có ví dụ quan hệ ban đầu phù hợp nhưng kết quả đổi sau khi thêm dữ liệu. [SAP — Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/HANA_CLOUD_DATABASE/4466fb5b5e3f4388a00b44aad5a4bffa/8f2711b81f9546dea8fde68b42042463.html).

Trong Datasphere hoặc BW/4HANA, lập lại hợp đồng grain và đối tác theo đối tượng đã nhập/thực thi tại đó. Không suy rằng một association được nhìn thấy trong metadata sẽ giữ nguyên mọi filter, quyền và đường join của CDS gốc. Bài này cung cấp phương pháp đối chiếu, không xác nhận một connector hoặc load mode cụ thể đã hỗ trợ đường sử dụng đó.

## 7. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Khai báo to-one vì muốn một dòng | Dữ liệu nhiều vẫn mơ hồ; tối ưu có thể cho kết quả khó giải thích | Profiling theo predicate, xử lý nguyên nhân rồi mới chốt metadata |
| Chỉ đếm theo Product | Gộp F1/F2/F5 và che khác công ty, nguồn, grain | Nhóm theo tuple đầy đủ của từng fact |
| Dùng `COUNT(*)` sau left join | Dòng không có target bị báo một | Đếm định danh đích không-null; giữ danh sách unmatched |
| Dùng text hoặc `DISTINCT` để đếm đối tác | Hai bản khác khóa cùng chữ bị gộp | Đếm các dòng đích thật và giữ LabelId/version |
| Chỉ thêm filter ngôn ngữ | Lịch sử, công ty hoặc nguồn khác vẫn khớp | Ghi và kiểm cả scope, ngôn ngữ, ngày và hiệu lực |
| Đổi left thành inner để hết nhãn null | F4 âm bị mất; báo cáo tăng dù không có nghiệp vụ mới | Giữ fact/ngoại lệ hoặc lượng hóa phạm vi loại theo hợp đồng được duyệt |
| Chọn `MAX(Text)` hoặc dòng mới nhất bất kỳ | Có một ô text nhưng không biết bản đúng | Dùng quy tắc chủ dữ liệu xác nhận, kiểm chồng hiệu lực và tính quyết định |
| Duyệt vì tổng/subtotal 180 khớp | Cặp F1/F2 có thể bị nhân nhưng net 0 | So multiplicity từng khóa, danh sách đối tác và ca đảo |
| Chỉ thử trường nguồn | Chưa kích hoạt cùng đường join như báo cáo có nhãn | So Q0 với Q1/Q2 thật, không suy từ một preview |
| Sửa bằng `SUM(DISTINCT Amount)` | Hai fact hợp lệ cùng tiền bị bỏ, lỗi mới thay lỗi cũ | Bảo toàn từng fact và xử lý quan hệ thay vì khử trùng số tiền |

## 8. Bài thực hành

### Bài 1. Đếm thật, không đếm theo nhãn

Nguồn có ba khóa riêng `K1`, `K2`, `K3`, cùng Product X. K1/K2 thuộc công ty A, K3 thuộc B. Target gồm X/A/VI/T1, X/A/EN/T2 và X/B/VI/T3; các dòng cùng nguồn/client và đều hiệu lực. Association dùng đủ company và yêu cầu VI.

Lập bảng khóa nguồn → danh sách đối tác → số đối tác. Sau đó cho biết nếu chỉ group Product thì kết luận sai ở đâu. Không coi K1/K2 là trùng chỉ vì dùng chung T1.

### Bài 2. Số hàng bằng nhau vẫn chưa đúng

Có bốn fact độc lập: A1=+70, A2=−20, B1=+40, B2=+10 triệu VND. Theo predicate sử dụng, số đối tác lần lượt là 2, 0, 1, 1. Hợp đồng giữ grain fact, thuộc tính tùy chọn.

Tính số hàng và tổng tiền của baseline, left join và inner join. Lập danh sách lỗi theo từng khóa và nêu tối thiểu ba kiểm tra ngoài tổng tiền trước khi dùng association.

### Bài 3. Lịch sử và nhãn cùng ngôn ngữ

Một fact của A/Product Y có ngày tham chiếu 20/11, số tiền +60. Có nhãn VI-L1 hiệu lực 01/01–31/12 và VI-L2 hiệu lực 15/11–31/12. Hai khoảng bao gồm cả hai đầu. Chủ nhãn xác nhận L2 bắt đầu 15/11 và L1 phải dừng 14/11. Một fact thứ hai của cùng A/Y có ngày 10/11, số tiền −5.

Lập bảng đối tác trước/sau sửa theo từng fact, nêu đầu ra tiền và nhãn mong đợi. Viết cách chặn khi chưa có xác nhận chủ dữ liệu; không tự dùng `MAX(LabelId)` làm quy tắc.

### Bài 4. Tổng vẫn đúng sau thay đổi

Bản được chấp nhận có bốn fact của A: R1=+100, R2=−100, R3=+50, R4=−10. Mỗi fact có một nhãn, tổng 40. Sau một đợt nạp nhãn, R1 và R2 cùng gặp hai nhãn hợp lệ theo predicate; R3/R4 vẫn một. U-A được xem cả bốn fact, U-0 không được xem tập được bảo vệ.

Lập biên bản PASS/FAIL có số hàng, số khóa, multiplicity, tiền và phạm vi quyền. Đề xuất hai bằng chứng cần thu và ba ca hồi quy trước khi cho lại đường tiêu thụ có nhãn, kể cả khi màn hình vẫn 40.

## 9. Câu hỏi tự kiểm tra

1. Vì sao khai báo `[0..1]` không tương đương “chọn tùy ý một dòng nếu có nhiều”?
2. Một fact không có đối tác sau left join, vì sao `COUNT(*)` có thể trả 1?
3. Lọc một ngôn ngữ có đủ chứng minh một text duy nhất không? Cần kiểm thêm gì?
4. Hai dòng doanh thu +100/−100 cùng bị nhân đôi. Tổng và số khóa phân biệt thay đổi thế nào, và kiểm nào bắt được lỗi?
5. Tại sao cần so truy vấn chỉ dùng trường nguồn với truy vấn thêm field đích, và phải lưu rõ scope/người dùng của cả hai?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu bốn bài thực hành</summary>

**Bài 1.** K1→T1→1; K2→T1→1; K3→T3→1. T2 bị loại theo VI; T3 không khớp công ty A. Có ba fact hợp lệ và ba quan hệ đã dùng, nhưng chỉ hai bản target phân biệt được tiêu thụ. Group theo Product làm mất grain nguồn và không chứng minh được từng dòng khớp bao nhiêu. Phía nguồn nhiều tới một đích là hợp lệ cho hai fact A; không được suy chiều ngược là một.

**Bài 2.** Baseline có 4 hàng, 4 khóa, tổng `70−20+40+10=100`. Left join có `2+1+1+1=5` hàng; tổng `140−20+40+10=170`. Inner join có 4 hàng nhưng chỉ 3 khóa; tổng `140+40+10=190`. A1 bị nhân; A2 bị mất ở inner. Cần kiểm phân bố `0/1/>1`, so số lần xuất hiện từng khóa với baseline và xác định đối tác/thời điểm/quyền của A1/A2. Giữ unmatched A2 chưa khắc phục được A1; chưa được dùng nhãn đơn cho báo cáo.

**Bài 3.** Bảng đối tác phải giữ riêng hai fact theo ngày tham chiếu, không nhóm chung theo A/Y:

| Fact | Trước sửa: đối tác / `m` / tiền sau left join | Sau sửa đã được xác nhận: đối tác / `m` / tiền |
|---|---|---|
| Ngày 20/11, nguồn +60 | L1 và L2 / 2 / +120 | L2 / 1 / +60 |
| Ngày 10/11, nguồn −5 | L1 / 1 / −5 | L1 / 1 / −5 |
| Tổng hai fact | 3 hàng, 2 khóa, 115 | 2 hàng, 2 khóa, 55 |

Ngày 10/11 vẫn thuộc L1 sau khi ngày cuối của L1 được sửa thành 14/11; ngày 20/11 chỉ còn L2. Khi chưa có quyết định hợp lệ, ghi mơ hồ, giữ baseline nguồn và chặn sử dụng thuộc tính như một nhãn duy nhất. Không thay metadata hoặc lấy MAX để che xung đột.

**Bài 4.** Biên bản sau nạp là **FAIL đường tiêu thụ có nhãn**, dù tổng vẫn đúng. Giữ Q0 làm baseline, không ghi đè biên bản đã chấp nhận trước nạp:

| Tiêu chí | Q0/bản được chấp nhận | Q1 sau nạp | Kết luận |
|---|---|---|---|
| Grain và số hàng | 4 fact, 4 hàng | 6 hàng mở rộng | FAIL hợp đồng giữ grain fact |
| Khóa phân biệt | R1–R4, 4 khóa | R1–R4, 4 khóa | Khớp tập khóa chưa đủ chứng minh đúng |
| Multiplicity theo thứ tự R1/R2/R3/R4 | 1/1/1/1 | 2/2/1/1 | FAIL R1 và R2; cần truy hai target-key tương ứng |
| Tiền có dấu | 100−100+50−10=40 | 200−200+50−10=40 | PASS phép cộng ròng, không cứu được grain sai |
| Phạm vi quyền | U-A được bốn fact; U-0 không được tập này | Chưa có kết quả thử runtime trong đề | Chưa kiểm chứng; phải chạy ca quyền trước khi mở lại |

Hai bằng chứng cần thu là: (1) bảng fact-key → toàn bộ target-key, predicate và snapshot nhãn sau nạp; (2) kết quả Q0/Q1 có danh tính, số hàng, tiền và multiplicity từng khóa. Bằng chứng thứ nhất giải thích nguyên nhân quan hệ, bằng chứng thứ hai chứng minh tác động thực tế trên đúng đường tiêu thụ.

| Ca hồi quy | Đầu vào và kết quả mong đợi | Bằng chứng chấp nhận |
|---|---|---|
| H1 — Khắc phục nhãn | Chủ nhãn xác nhận bản đúng; mỗi R chỉ còn một đối tác; Q1 có 4 hàng, 4 khóa và 40 | Danh sách đối tác sau sửa và Q0/Q1 cùng snapshot; không chọn bản ghi tùy ý |
| H2 — Nhân cặp net-zero | Trong dữ liệu thử độc lập, thêm lại nhãn trùng cho R1/R2; Q1 thành 6 hàng nhưng vẫn 40 | Kiểm `m>1` hoặc multiplicity phải báo lỗi, ngăn chấp nhận chỉ vì total khớp |
| H3 — Quyền theo danh tính | U-A nhận đúng R1–R4, 4 hàng và 40; U-0 không nhận các fact, nhãn liên quan hay tổng 40 qua đường được kiểm | Log/kết quả của hai danh tính cùng hợp đồng; không dùng kết quả admin thay ca âm tính |

Chủ nhãn xác nhận nguyên nhân và quy tắc hiệu lực; nhóm CDS xác nhận predicate/đường tiêu thụ; chủ chỉ tiêu chấp nhận số và các ngoại lệ; người phụ trách phân quyền xác nhận ca quyền. Chỉ mở lại sau khi các cổng này có bằng chứng đạt, không dựa riêng vào screenshot 40.

</details>

<details>
<summary>Đối chiếu năm câu hỏi tự kiểm tra</summary>

1. Cardinality mô tả quan hệ mà mô hình kỳ vọng và có thể được runtime/optimizer sử dụng. Nó không đưa ra quy tắc chọn bản ghi đúng, không sửa hai dòng đang cùng thỏa predicate.
2. Left join vẫn tạo một hàng nguồn với các cột đích null khi không có match. `COUNT(*)` đếm hàng đó; `COUNT(TargetId)` mới trả 0 nếu TargetId không-null ở bản ghi thật.
3. Chưa đủ. Vẫn có thể trùng cùng ngôn ngữ, khác company/source hoặc chồng hiệu lực. Đếm theo khóa và toàn bộ filter thật, kiểm phạm vi ngày và quyền đọc.
4. Net vẫn 0 và số khóa phân biệt vẫn 2, nhưng hàng từ 2 thành 4; mỗi khóa xuất hiện hai lần. Kiểm multiplicity và tập target-key bắt lỗi mà phép cộng ròng không thấy.
5. Field đích có thể làm path được tiêu thụ thành join và bộc lộ fanout hoặc thiếu match. Scope/người dùng/mốc dữ liệu khác nhau cũng đổi tập tham chiếu, nên chỉ so các truy vấn có hợp đồng kiểm rõ ràng, không kết luận từ hai tổng khác ngữ cảnh.

</details>

## 11. Checklist nghiệm thu trước khi sử dụng association

- [ ] Đã ghi đúng entity, edition/release, đường truy cập và phiên bản predicate cần dùng.
- [ ] Grain và tuple khóa nguồn được xác minh; nguồn không trùng khóa chưa giải thích.
- [ ] Khóa/grain đích và định danh target không-null dùng để đếm đã được xác nhận.
- [ ] Mọi điều kiện nguồn/client, tổ chức, mã, ngôn ngữ, hiệu lực đều có lý do nghiệp vụ.
- [ ] Có phân bố `N0/N1/Nmulti`, danh sách khóa cụ thể và snapshot của phép đo.
- [ ] Tất cả trường hợp `m>1` đã được giải thích; không dùng khai báo to-one làm cách khử trùng.
- [ ] Chính sách thiếu đối tác rõ ràng; không loại fact âm hoặc đảo để làm đẹp kết quả.
- [ ] Đã so multiplicity từng khóa, số hàng, số khóa và số tiền có dấu theo currency/công ty.
- [ ] Đã thử trường nguồn, field đích và filter/group thực tế của đường tiêu thụ.
- [ ] Có ca cặp net-zero bị nhân/mất để chứng minh tổng đúng là chưa đủ.
- [ ] Kết quả theo danh tính được so với tập tham chiếu riêng, không lộ dữ liệu qua text/tổng/detail.
- [ ] Đã ghi người xác nhận, ngoại lệ còn mở và điều kiện kiểm lại sau nạp hoặc thay mô hình.

## 12. Ghi nhớ

Bằng chứng tốt không phải “association có cardinality 1”, mà là “trong đúng source, predicate, snapshot và quyền này, mỗi khóa nguồn có các đối tác cụ thể như sau; đường tiêu thụ giữ đúng grain, số tiền và phạm vi được phép”. Nếu quan hệ nhiều là thật, hãy mô hình hóa nó đúng. Nếu dữ liệu vi phạm quan hệ một, hãy giải quyết nguyên nhân trước khi biến một field liên quan thành chiều phân tích.

## 13. Tài liệu tham khảo

Các nguồn sau là tài liệu SAP chính thức đã kiểm tra tên và phạm vi. Cần chọn đúng bản tài liệu theo release triển khai; các bảng, khóa và số liệu trong bài là dữ liệu học tập, không phải đối tượng được SAP cam kết có sẵn.

1. [SAP ABAP Keyword Documentation — CDS View Entity, Cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-cardinality): tra ý nghĩa cardinality, phía nguồn/đích và hệ quả khi không phù hợp dữ liệu.
2. [SAP ABAP Data Models — Using Associations](https://help.sap.com/docs/abap-cloud/abap-data-models/using-associations?locale=en-US): tra path target field, filter và kiểu join khi tiêu thụ association.
3. [SAP ABAP Keyword Documentation — CDS View Entity, Associations and Joins](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-associations-and-joins): phân biệt công bố association với việc sử dụng field đích trong truy vấn.
4. [SAP ABAP Keyword Documentation — Path Expression Cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-path-expr-cardinality): tra cardinality trong path có filter và các điều kiện cú pháp, không coi đó là kiểm dữ liệu tự động.
5. [SAP HANA Platform Performance Guide — Prerequisites for Pruning Join Columns](https://help.sap.com/docs/SAP_HANA_PLATFORM/9de0171a6027400bb3b9bee385222eff/37f9b240692f4e0e87c2e7d91387a0c1.html): hiểu phạm vi tối ưu join và trách nhiệm bảo đảm số đối tác đúng với cardinality.
6. [SAP HANA Cloud Performance Guide — Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/HANA_CLOUD_DATABASE/4466fb5b5e3f4388a00b44aad5a4bffa/8f2711b81f9546dea8fde68b42042463.html): các ví dụ cardinality sai từ đầu, sau đổi mô hình hoặc sau khi nạp thêm dữ liệu.
7. [SAP ABAP Keyword Documentation — ABAP CDS in Release 7.58](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-in-abap-release-7-58): đối chiếu mốc bổ sung cú pháp cardinality dạng chữ, không giả định mọi hệ ABAP hỗ trợ cùng cú pháp.

# Tạo transformation flow ghi kết quả vào bảng đích

> **Trọng tâm bài học:** Tạo transformation flow phải nối được hợp đồng nguồn, logic biến đổi, mapping và tác động lên bảng đích; output đúng chưa bảo đảm trạng thái cuối đúng sau chạy lại. **Nguyên tắc cốt lõi:** Chỉ nghiệm thu khi grain, khóa, payload, currency và cut khớp chuẩn độc lập, đồng thời giữ riêng cổng ownership, chất lượng và bằng chứng runtime.

## Mục tiêu học tập

- Thiết kế hợp đồng dòng đích, đầy đủ bảy trường khóa và mapping 16 cột từ output transform.
- Phân biệt Load Type của nguồn với tác động append, upsert và thay toàn ảnh lên target hiện có.
- Tính trạng thái C17/C18, số khóa thiếu/thừa/lặp và tổng có dấu theo từng currency sau các ca chạy lại độc lập.
- Kiểm chứng bộ lọc, left join và các cờ chất lượng mà không mất dòng 0 hoặc nhân chứng từ.
- Liên kết định nghĩa được duyệt, bản triển khai, run và readback; ghi UNKNOWN khi chưa có bằng chứng.
- Viết hồ sơ bàn giao có cổng HOLD, vùng ngoài phạm vi phải bảo toàn và giới hạn chưa kiểm SAP runtime.

Một view có thể trả về đúng tám dòng nhưng bảng đích sau lần nạp lại vẫn có chín dòng, hoặc có đúng tám dòng nhưng sai chứng từ. Khi tạo transformation flow, công việc không dừng ở nối nguồn với đích. Người thiết kế cần chỉ ra kết quả nào phải tồn tại ở đích, khóa nào nhận diện một kết quả, cấu hình nào sẽ ghi nó và bằng chứng nào cho phép sử dụng dữ liệu sau đó.

Bài thuộc chương **Biến đổi Datasphere** của module **SAP_DATA_ANALYTICS**: xây dựng và kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu từ chứng từ SAP. Tình huống đi từ các dòng chứng từ đã được đưa vào lớp local đến bảng chi tiết phục vụ mô hình báo cáo. Những vấn đề trích xuất CDS, vận hành replication flow hay thiết kế báo cáo SAC không được làm lại ở đây.

**Ranh giới thực hành.** Toàn bộ tên, chứng từ, số tiền, mốc dữ liệu và kết quả dưới đây là tổng hợp. Bài chỉ dựng phương án và kiểm mảng trong bộ nhớ, không tạo connection, không đăng nhập SAP, không tạo bảng thật, không deploy và không Run một transformation flow thật. Các bước giao diện là runbook để đọc và kiểm thiết kế trong sandbox được cấp quyền; chúng không cấp quyền thực hiện. Không đưa bí mật, dữ liệu cá nhân hoặc chứng từ thật vào mã minh họa.

## 1. Xác định sản phẩm trước khi mở trình thiết kế

### 1.1 Transformation flow tạo một kết quả được lưu

SAP mô tả transformation flow gồm một phần biến đổi bằng graphical hoặc SQL view transform, sau đó ánh xạ kết quả vào bảng local đích. Một lần chạy là một công việc có điểm kết thúc, không phải mặc nhiên một luồng liên tục. Nguồn được hỗ trợ và khả năng tải thay đổi phải được kiểm riêng; không suy rằng một view truy vấn được thì luôn dùng được trong mọi flow. [SAP: Creating a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md)

Sản phẩm của bài là bảng chi tiết `LAB_TF07_TARGET`, không phải bảng tổng theo nhóm chi phí. Một dòng đích tương ứng một dòng chứng từ trong phạm vi đã chốt. Dữ liệu chủ chỉ thêm thuộc tính để phân nhóm; không làm thay đổi grain của chứng từ.

Hợp đồng sản phẩm tổng hợp:

| Nội dung | Quy ước của bài |
|---|---|
| Mục tiêu | Chuẩn bị chi tiết có nhóm trung tâm chi phí để bước sau xây mô hình báo cáo |
| Space | Standard space dùng SAP HANA Database storage; không minh họa Spark/file space |
| Nguồn chi tiết | `LAB_TF07_INPUT`, ảnh dữ liệu đã cố định theo `cut_id` |
| Nguồn tham chiếu | `LAB_TF07_CENTER`, phiên bản danh mục cùng manifest |
| Phạm vi | system `S4L`, client `100`, ledger `0L`, company `0010`, năm 2026, ngày ghi sổ trong tháng 11 |
| Grain đích | Một dòng cho một khóa dòng chứng từ đầy đủ |
| Khóa nghiệp vụ | system + client + ledger + company + fiscalYear + document + item |
| Số tiền | Đã có dấu; số nguyên minor units; không nhân dấu theo debit/credit lần nữa |
| Tiền tệ | VND và USD được giữ và đối chiếu riêng |
| Thiếu tham chiếu | Giữ dòng chứng từ, đánh dấu nguyên nhân và nhóm `UNASSIGNED` |
| Trạng thái thời gian | Bảng biểu diễn ảnh hiện tại tại một cut, không tự trở thành lịch sử bất biến |
| Điều kiện sử dụng | Đúng khóa/payload/tổng, đúng cut, đúng cấu hình có hiệu lực và đủ bằng chứng vận hành |

Đây là hợp đồng học tập, không phải khẳng định khóa hoặc các cột trên là metadata của một CDS SAP chuẩn. Khi thay nguồn thật, phải xác minh lại tài liệu và chủ dữ liệu. Giữ nguyên mã `0010` dưới dạng chuỗi; số `10` không phải biểu diễn thay thế được tự động chấp nhận.

### 1.2 Ba câu hỏi độc lập về tính đúng

1. **Logic biến đổi có đúng không?** Bộ lọc, phép nối và projection tạo đúng tập mong đợi từ bộ nguồn cố định hay chưa?
2. **Tác động ghi có đúng không?** Tập hiện có cộng với cách ghi sẽ cho đúng bảng đích hay để lại dòng cũ, nhân bản hoặc ghi đè sai khóa?
3. **Bằng chứng đang nói về phiên bản nào?** Kết quả preview, cấu hình đã duyệt, bản triển khai và lần chạy có thực sự liên kết với nhau không?

Một câu trả lời “đã Validate” chỉ giải quyết một phần của câu đầu, không thay thế hai câu sau. Ngược lại, nhãn Completed của một lần chạy cũng chưa chứng minh logic nghiệp vụ đúng.

### 1.3 Đừng chọn khóa theo sự tiện lợi của bảng đích

Nếu đích dùng riêng `document` làm primary key, hai item của cùng chứng từ sẽ cạnh tranh cùng một khóa. Nếu dùng thêm `load_batch` vào khóa của bảng hiện tại để tránh lỗi trùng, chạy lại cùng bộ chứng từ với batch khác có thể biến một giao dịch thành hai dòng. Cách đặt khóa phải xuất phát từ sản phẩm.

Bài giữ bảy thành phần khóa. `cut_id`, `rule_version` và `load_batch` là bằng chứng của tập hiện tại, không thuộc khóa. Nếu mục tiêu là lưu lịch sử nhiều ảnh, cần một hợp đồng khác có grain lịch sử, tiêu chí phiên bản và chính sách tiêu thụ rõ ràng; không chỉ thêm cột cho qua lỗi.

## 2. Phân biệt bốn lớp cấu hình

### 2.1 Hình dạng nguồn, hình dạng output và hình dạng đích

Ghi rõ ba bảng mô tả trước khi nối node:

- Nguồn có tên trường, kiểu, ý nghĩa và phạm vi nào?
- Output transform dự kiến có những cột nào sau filter/join/calculation?
- Bảng đích thực sự chấp nhận kiểu, độ dài, nullability và khóa nào?

Hai trường cùng tên `amount` vẫn có thể khác đơn vị hoặc chính sách dấu. Hai trường `company` cùng có kiểu string vẫn có thể thuộc hai miền mã khác nhau. Automapping là điểm bắt đầu để kiểm, không phải bằng chứng ngữ nghĩa.

### 2.2 Load Type không đồng nghĩa cách thay thế nội dung đích

Trong phạm vi tài liệu được đối chiếu, **Initial Only** đọc bộ dữ liệu đầy đủ của nguồn; **Initial and Delta** cần điều kiện Delta Capture phù hợp và có hành vi lần đầu/những lần sau khác nhau. Bài chọn nhánh **Initial Only**, nguồn local không Delta Capture, để tách việc tạo output khỏi bài toán theo dõi delta. Không gọi một bộ lọc ngày cập nhật tự viết là cơ chế delta của SAP. [SAP: Creating a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md)

Hai trục phải ghi riêng:

| Trục | Câu hỏi cần trả lời | Quyết định trong bài |
|---|---|---|
| Tập nguồn được đọc | Toàn ảnh hay thay đổi đã được cơ chế hỗ trợ nhận diện? | Đọc toàn ảnh C17 hoặc C18 theo manifest |
| Tác động lên đích | Thay toàn bộ, thêm mới, cập nhật theo khóa; xử lý khóa vắng thế nào? | Phân tích ba mô hình trên bản sao trong bộ nhớ |

Đọc lại toàn ảnh không tự làm đích trở thành ảnh mới. Nếu chỉ upsert, khóa không còn trong nguồn có thể vẫn nằm ở đích. Nếu chỉ append, lần đọc sau có thể thêm bản sao. Nếu chọn xóa toàn bộ, tác động có thể vượt xa tập được nguồn lọc ra.

### 2.3 Tùy chọn đích cần được coi là quyết định có tác động dữ liệu

Tài liệu target nêu: bật **Delete All Before Loading** xóa nội dung bảng đích trước khi nạp; khi không bật, các dòng mới được thêm và dòng có khóa phù hợp có thể được cập nhật bằng UPSERT nếu bảng có primary key. Cột cùng tên/kiểu tương thích có thể được tự map, nhưng vẫn cần kiểm lại. Các điều kiện Delta Capture của đích có giới hạn riêng. [SAP: Create or Add a Target Table to a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md)

Vì vậy, trong thiết kế của bài:

- Không dùng một bảng chia sẻ nhiều công ty làm đích thay toàn bộ cho flow chỉ lọc company `0010`.
- Không xem tùy chọn này như thao tác “xóa trong phạm vi WHERE của nguồn”.
- Không thử tùy chọn trên bảng thật để tìm hiểu tác động.
- Nếu chưa xác nhận quyền sở hữu, audience, người tiêu thụ, bản sao phục hồi và khả năng gián đoạn, giữ HOLD trước hành động ghi.

Các phép `replaceSnapshot`, `append` và `upsert` trong oracle chỉ tạo mảng mới. Chúng giải thích tác động toán học theo giả định đã nêu, không mô phỏng tính nguyên tử, rollback hoặc bảo đảm recovery của SAP.

### 2.4 Cấu hình thiết kế và phiên bản chạy

Save lưu định nghĩa design-time; Deploy đưa định nghĩa sang runtime. Không lấy ảnh editor đang mở làm bằng chứng rằng lần chạy đã dùng logic đó. Khi nghiệm thu cần nối được định nghĩa được duyệt, bản triển khai và đúng run. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Trong hồ sơ học tập, dùng ba nhãn riêng:

| Nhãn | Ý nghĩa | Không chứng minh |
|---|---|---|
| `RULE_TF07_1` | Phiên bản quy tắc fixture do bài tự đặt | Phiên bản object nội bộ SAP |
| `C17` hoặc `C18` | Manifest ảnh nguồn tổng hợp | Thời điểm commit hay watermark thật |
| `PLAN_RUN_01` hoặc `PLAN_RUN_02` | Mã kế hoạch ghi của ví dụ | Run ID do monitor SAP cấp |

Khi có môi trường thật được phép, các ID runtime phải được quan sát từ đúng hệ thống; không tự bịa để điền đủ biên bản.

## 3. Bộ nguồn tự chứa để thiết kế và đối chiếu

### 3.1 Chứng từ đầu vào C17

Mọi dòng có `sourceSystem=S4L`, `client=100`, `ledger=0L`, `fiscalYear=2026`, `cut_id=C17`, trừ các cột được nêu khác. `amountMinor` đã có dấu. Document và item là chuỗi, giữ nguyên số 0 đầu. Nhãn F01–F10 chỉ giúp đọc bài, không phải khóa dữ liệu.

| Nhãn | company | document | item | postingDate | center | currency | amountMinor |
|---|---|---|---|---|---|---|---:|
| F01 | 0010 | 000001 | 001 | 2026-11-03 | C10 | VND | 1200000 |
| F02 | 0010 | 000001 | 002 | 2026-11-03 | C20 | VND | -200000 |
| F03 | 0010 | 000002 | 001 | 2026-11-06 | C10 | USD | 12500 |
| F04 | 0010 | 000002 | 002 | 2026-11-06 | C10 | USD | -500 |
| F05 | 0010 | 000003 | 001 | 2026-11-10 | C99 | VND | 0 |
| F06 | 0010 | 000004 | 001 | 2026-11-12 | NULL | VND | 350000 |
| F07 | 0010 | 000005 | 001 | 2026-11-20 | C20 | VND | -150000 |
| F08 | 0010 | 000006 | 001 | 2026-11-24 | C30 | USD | 2500 |
| F09_OUT | 0020 | 000007 | 001 | 2026-11-24 | C10 | VND | 900000 |
| F10_OUT | 0010 | 000008 | 001 | 2026-12-01 | C10 | VND | 800000 |

Phạm vi tháng 11 được viết bằng khoảng nửa mở `[2026-11-01, 2026-12-01)`. Với ngày ISO trong fixture, so chuỗi cùng định dạng có thể dùng trong oracle. Khi nguồn thật là timestamp, phải xác định timezone và kiểu trước; không mang cách so chuỗi này sang mọi loại dữ liệu.

F09_OUT bị loại vì company, F10_OUT vì ngày. Hai dòng này vẫn thuộc hồ sơ nguồn để giải thích vì sao đọc 10 dòng nhưng chỉ mong đợi 8 dòng đích. Không cộng chúng vào tổng nghiệm thu của company `0010` tháng 11.

### 3.2 Danh mục trung tâm C17_REF

Mọi dòng có `sourceSystem=S4L`, `client=100`.

| company | center | centerGroup |
|---|---|---|
| 0010 | C10 | OPERATIONS |
| 0010 | C20 | SUPPORT |
| 0010 | C30 | SALES |
| 0020 | C10 | INTERNATIONAL |

Khóa danh mục là `sourceSystem, client, company, center`. Dòng `0020/C10` cố ý hiện diện để phát hiện join thiếu company. Không lọc bỏ nó chỉ để một phép nối sai có vẻ đúng.

Danh mục không có `0010/C99`. F06 còn thiếu mã center ngay từ chứng từ. Hai ca đều nhận nhóm trình bày `UNASSIGNED`, nhưng phải có cờ khác nhau:

- `MISSING_MASTER`: có center `C99` nhưng không tìm được bản tham chiếu.
- `MISSING_CENTER`: bản nguồn không có center.
- `MATCHED`: tìm đúng một bản tham chiếu theo đầy đủ khóa.

Nếu có hai bản master cho cùng khóa, không tự chọn một bản. Đây là lỗi tính duy nhất, phải dừng mô hình fixture bằng thông báo rõ. Left join không bảo đảm một dòng mỗi fact nếu phía phải có nhiều match.

### 3.3 Kết quả độc lập E17

Bảng sau là oracle được khai báo từ hợp đồng và tính tay, không lấy từ đích đang kiểm. Các thành phần khóa chung được giữ nguyên, `cut_id=C17`, `rule_version=RULE_TF07_1`, `load_batch=PLAN_RUN_01`.

| document/item | currency | signedMinor | sourceCenter | centerGroup | qualityCode |
|---|---|---:|---|---|---|
| 000001/001 | VND | 1200000 | C10 | OPERATIONS | MATCHED |
| 000001/002 | VND | -200000 | C20 | SUPPORT | MATCHED |
| 000002/001 | USD | 12500 | C10 | OPERATIONS | MATCHED |
| 000002/002 | USD | -500 | C10 | OPERATIONS | MATCHED |
| 000003/001 | VND | 0 | C99 | UNASSIGNED | MISSING_MASTER |
| 000004/001 | VND | 350000 | NULL | UNASSIGNED | MISSING_CENTER |
| 000005/001 | VND | -150000 | C20 | SUPPORT | MATCHED |
| 000006/001 | USD | 2500 | C30 | SALES | MATCHED |

Kiểm soát tổng:

- VND: `1200000 - 200000 + 0 + 350000 - 150000 = 1200000` minor.
- USD: `12500 - 500 + 2500 = 14500` minor, tương ứng 145,00 USD theo đơn vị bài.
- Có 8 dòng vật lý và 8 khóa phân biệt; 6 MATCHED, 1 MISSING_MASTER, 1 MISSING_CENTER.
- OPERATIONS: VND 1200000, USD 12000; SUPPORT: VND -350000; SALES: USD 2500; UNASSIGNED: VND 350000 từ hai dòng.

Không cộng VND với USD. Không loại dòng 0 chỉ vì không làm thay đổi tổng. Tính đúng lớp chi tiết có thể PASS trong fixture trong khi chất lượng phân nhóm vẫn HOLD: hợp đồng báo cáo chưa cho phép `UNASSIGNED` thì hai ngoại lệ phải được giải quyết trước khi bàn giao sản phẩm phân nhóm.

## 4. Thiết kế transform và bảng đích

### 4.1 Kế hoạch node

Trên giấy, luồng gồm các bước sau:

1. Đọc ảnh C17 đã được đóng băng và danh mục C17_REF.
2. Filter nguồn chứng từ theo toàn bộ phạm vi đã chốt.
3. Kiểm nguồn không thiếu khóa, không trùng khóa và không sai đơn vị/kiểu của amount.
4. Kiểm danh mục duy nhất theo đầy đủ khóa.
5. Left join chứng từ với danh mục bằng system/client/company/center.
6. Giữ mã center nguồn, thêm centerGroup và qualityCode.
7. Projection có tên cột và kiểu khớp hợp đồng đích.
8. Kiểm output bằng E17 trước khi xem xét cách ghi.
9. Phân tích trạng thái đích hiện tại và cấu hình ghi.
10. Sau hành động được phép trong môi trường thật, đọc lại đích và đối chiếu lại; trong bài chỉ làm bước tương đương trên mảng.

Sơ đồ sau thể hiện các cổng thiết kế và kiểm chứng; mọi nhánh ghi chỉ là mô hình trên mảng, không phải lệnh chạy tenant.

```mermaid
flowchart TD
    A["Chốt manifest, phạm vi và grain"] --> B["Kiểm khóa nguồn và danh mục duy nhất"]
    B --> C["Filter, left join và projection 16 cột"]
    C --> D{"Output khớp E17 hoặc E18?"}
    D -- Không --> H["HOLD: điều tra khóa, payload và tiền tệ"]
    D -- Có --> E["Đọc schema, dữ liệu hiện có và owner đích"]
    E --> F{"Tác động ghi và vùng bất biến đã rõ?"}
    F -- Chưa --> U["HOLD: không đề xuất ghi thử"]
    F -- Rõ --> G["Mô hình hóa nhận lại và ảnh mới"]
    G --> I["Đối chiếu toàn target theo cùng cut"]
    I --> J{"Đủ cổng dữ liệu, chất lượng và runtime?"}
    J -- Chưa --> K["Bàn giao kết luận riêng và bằng chứng còn thiếu"]
    J -- Có --> L["Trình người có thẩm quyền quyết định sử dụng"]
```

Graphical view transform cho phép ghép nguồn và thêm các operator trong flow. Nếu dùng input parameter, phải thiết kế và gán giá trị theo yêu cầu của đối tượng nguồn; không để một tham số phạm vi thiếu rồi hiểu đó là “tất cả dữ liệu”. [SAP: Create a Graphical View in a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-graphical-view-in-a-transformation-flow-c65e37c.md)

Không thêm aggregation trong bài. Aggregation sẽ đổi grain, kéo theo khóa đích và phép kiểm khác. Một bảng đích tên “chi tiết” nhưng output đã tổng theo currency không đáp ứng hợp đồng dù tổng tiền khớp.

### 4.2 SQL minh họa cho cùng output

Đây là truy vấn thiết kế cho object tổng hợp, không phải script kết nối hoặc lệnh nạp. Nó giả định hai bảng đã qua cổng kiểm khóa và chất lượng ở trên. Không thay preflight bằng truy vấn này: nếu master trùng, LEFT JOIN vẫn nhân dòng.

```sql
-- DESIGN ONLY: object và dữ liệu tổng hợp, chưa validate trên SAP HANA.
SELECT
    F."sourceSystem" AS "sourceSystem",
    F."client" AS "client",
    F."ledger" AS "ledger",
    F."company" AS "company",
    F."fiscalYear" AS "fiscalYear",
    F."document" AS "document",
    F."item" AS "item",
    F."postingDate" AS "postingDate",
    F."center" AS "sourceCenter",
    F."currency" AS "currency",
    CAST(F."amountMinor" AS DECIMAL(23, 0)) AS "signedMinor",
    CASE
        WHEN F."center" IS NULL THEN 'UNASSIGNED'
        WHEN D."center" IS NULL THEN 'UNASSIGNED'
        ELSE D."centerGroup"
    END AS "centerGroup",
    CASE
        WHEN F."center" IS NULL THEN 'MISSING_CENTER'
        WHEN D."center" IS NULL THEN 'MISSING_MASTER'
        ELSE 'MATCHED'
    END AS "qualityCode",
    F."cut_id" AS "cut_id",
    'RULE_TF07_1' AS "rule_version",
    'PLAN_RUN_01' AS "load_batch"
FROM "LAB_TF07_INPUT" F
LEFT JOIN "LAB_TF07_CENTER" D
  ON F."sourceSystem" = D."sourceSystem"
 AND F."client" = D."client"
 AND F."company" = D."company"
 AND F."center" = D."center"
WHERE F."sourceSystem" = 'S4L'
  AND F."client" = '100'
  AND F."ledger" = '0L'
  AND F."company" = '0010'
  AND F."fiscalYear" = '2026'
  AND F."postingDate" >= '2026-11-01'
  AND F."postingDate" < '2026-12-01'
  AND F."cut_id" = 'C17';
```

SQL view transform là một editor bên trong flow, không phải một view được tự lưu/triển khai độc lập với flow. SAP có các giới hạn về chức năng SQL và cấu trúc output; người thiết kế vẫn phải kiểm tên, kiểu và thông báo validation trong đúng môi trường được cấp quyền. [SAP: Create an SQL View in a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-an-sql-view-in-a-transformation-flow-775e0ab.md)

Bốn điểm cố ý trong truy vấn:

- Không đổi dấu `amountMinor`: nguồn đã cung cấp signed amount.
- Không đặt `D.center IS NOT NULL` ở WHERE: làm vậy sẽ loại ngoại lệ thay vì giữ chứng từ.
- Không dùng DISTINCT: bản sao master phải bị phát hiện, không được chữa bằng che output.
- `load_batch` là hằng minh họa của kế hoạch, không tự nhận là runtime Run ID. Với C18, kế hoạch phải đổi cut và batch có kiểm soát; không đổi nhãn C17 thành C18 mà giữ dữ liệu cũ.

### 4.3 Hợp đồng mapping sang đích

Trong bảng dưới, độ dài là thiết kế lab để kiểm sự tương thích, không phải giới hạn SAP chuẩn cho từng trường. Với môi trường thật, phải kiểm metadata nguồn và target thực tế.

| Output transform | Cột đích | Kiểu dự kiến của lab | Khóa | Điều cần kiểm |
|---|---|---|---|---|
| sourceSystem | sourceSystem | String(8) | Có | Không mất miền hệ thống |
| client | client | String(3) | Có | Giữ `100`, không dùng số để suy độ dài |
| ledger | ledger | String(2) | Có | Giữ `0L` |
| company | company | String(4) | Có | Giữ `0010`, không trim số 0 đầu |
| fiscalYear | fiscalYear | String(4) | Có | Năm thuộc khóa, không thay bằng năm ngày chạy |
| document | document | String(10) | Có | Không cast số, không cắt chuỗi |
| item | item | String(3) | Có | Hai item cùng chứng từ là hai khóa |
| postingDate | postingDate | Date | Không | Cách chuyển từ dữ liệu nguồn được xác nhận |
| sourceCenter | sourceCenter | String(8), nullable | Không | NULL được giữ để giải thích thiếu mã |
| currency | currency | String(3) | Không | Theo từng dòng, không hard-code VND |
| signedMinor | signedMinor | Decimal(23,0) | Không | Đúng dấu và đơn vị; không chia 100 lần nữa |
| centerGroup | centerGroup | String(20) | Không | Đủ dài cho UNASSIGNED/OPERATIONS |
| qualityCode | qualityCode | String(20) | Không | Có lý do thiếu riêng, không chỉ nhãn chung |
| cut_id | cut_id | String(8) | Không | Khớp manifest đã đọc |
| rule_version | rule_version | String(16) | Không | Đúng bộ quy tắc kế hoạch |
| load_batch | load_batch | String(16) | Không | Mã bằng chứng lab, không thay khóa nghiệp vụ |

Không tự sửa target có consumer chỉ để mapping hết màu đỏ. Nếu `company` đang là Integer hoặc `signedMinor` có scale khác, cần quyết định thay schema được duyệt hoặc tạo một đích tách biệt theo quy trình, rồi kiểm ảnh hưởng. Tương thích kỹ thuật không đồng nghĩa chấp nhận nghiệp vụ.

### 4.4 Preflight trước khi một hành động ghi có thể được xét duyệt

Trong bài, mọi câu trả lời được viết thành hồ sơ, không có hành động ghi SAP.

| Cổng | Bằng chứng cần có | Nếu thiếu |
|---|---|---|
| Định danh | Đúng tenant/space/flow/source/target và owner | Không đoán từ tên gần giống |
| Phạm vi | Cut, bộ lọc, danh mục và grain đã được chốt | HOLD định nghĩa sản phẩm |
| Khả năng hỗ trợ | Source type, space storage, load type, target mode đúng tài liệu phiên bản | Ghi UNVERIFIED |
| Quyền | Quyền thiết kế khác quyền run/schedule và quyền đọc dữ liệu | Nhờ đúng owner, không mở rộng quyền để vượt cổng |
| Schema | Đủ cột/kiểu/độ dài/nullability/PK và mapping được đọc lại | HOLD mapping |
| Dữ liệu hiện có | Có gì ở target, ai đang dùng, có chung phạm vi khác không | Không coi chưa xem được là bảng rỗng |
| Tác động | Phân tích append/upsert/thay toàn bộ và khóa vắng nguồn | HOLD lựa chọn ghi |
| Phiên bản | Định nghĩa duyệt nối được với bản triển khai/run dự kiến | Không lấy draft làm runtime |
| Phục hồi | Phương án đã được đúng người duyệt, không hứa rollback mặc định | Không thử trên bảng thật |
| Nghiệm thu | E17, phép đọc target, ngưỡng dữ liệu và cổng consumer | Chưa mở downstream |

Nếu chọn một đích thử nghiệm chuyên biệt chỉ chứa phạm vi này, hồ sơ có thể đề xuất mô hình thay toàn ảnh để chứng minh kết quả hiện tại. Nếu target dùng chung, chính đề xuất đó phải bị từ chối trước khi ghi; không “cứ chạy rồi lọc báo cáo lại”.

## 5. Phân tích lần ghi đầu và lần ghi tiếp theo

### 5.1 Lần đầu vào đích rỗng không đủ phân biệt các cách ghi

Với target rỗng, cả append, upsert đúng khóa và thay ảnh đều có thể cho tám dòng E17. Vì vậy, một lần đầu thành công chưa chứng minh chạy lặp đúng.

Cần thêm hai chiều thử độc lập:

- Cùng cut, cùng dữ liệu được gửi lại: target có bị nhân đôi không?
- Cut mới có cập nhật, thêm và khóa không còn hiện diện: target có hội tụ về ảnh mới không?

Bài chỉ phân tích kết quả mảng của các mô hình. Không dùng nó làm khẳng định cách commit thật của engine, đặc biệt trong trường hợp flow bị ngắt giữa chừng.

### 5.2 Ảnh nguồn mới C18

C18 giữ quy tắc và phạm vi nhưng thay đổi nội dung như sau:

| Thay đổi so với C17 | Ý nghĩa trong fixture |
|---|---|
| F02: -200000 → -250000 VND | After-image mới thay số tiền cũ, không cộng hai ảnh |
| F04 không còn trong ảnh nguồn | Hợp đồng bảng hiện tại yêu cầu khóa đó không còn ở kết quả mới |
| F06: center NULL → C10 | Bổ sung phân nhóm, số tiền không đổi |
| Thêm F09: document 000009/item001, C30, VND 100000 | Giao dịch mới hợp lệ |
| Mọi dòng C18 có cut_id C18 | Chỉ vì ảnh đã được dựng độc lập, không phải đổi nhãn tùy tiện |

C18 có tám khóa: loại `000002/002`, thêm `000009/001`; các khóa khác giữ nguyên. E18 độc lập phải có:

- VND: `1200000 - 250000 + 0 + 350000 - 150000 + 100000 = 1250000`.
- USD: `12500 + 2500 = 15000`.
- 7 MATCHED, 1 MISSING_MASTER, không còn MISSING_CENTER.
- OPERATIONS VND 1550000/USD 12500; SUPPORT VND -400000; SALES VND 100000/USD 2500; UNASSIGNED VND 0 với một dòng F05.

F04 vắng ở C18 chỉ là dữ kiện của hai ảnh tổng hợp. Bài không nói đó là thông điệp DELETE của một connector, cũng không suy cơ chế Delta Capture từ sự vắng mặt.

### 5.3 Ma trận mô hình ghi

Mỗi dòng là một ca độc lập, không cộng kết quả các ca.

| Ca | Mô hình trên mảng | Target sau ca | VND minor | USD minor | Kết luận theo hợp đồng ảnh hiện tại |
|---|---|---:|---:|---:|---|
| A | Target rỗng nhận E17 bằng thay ảnh | 8 dòng/8 khóa | 1200000 | 14500 | PASS fixture C17 |
| B | Append E17 vào E17 đã có | 16 dòng/8 khóa | 2400000 | 29000 | HOLD, tám bản sao dư |
| C | Upsert E17 vào E17, PK đầy đủ | 8 dòng/8 khóa | 1200000 | 14500 | PASS fixture C17 |
| D | Upsert E18 vào E17, PK đầy đủ | 9 dòng/9 khóa | 1250000 | 14500 | HOLD, F04 cũ vẫn còn |
| E | Thay ảnh bằng E18 trên target chuyên biệt, phạm vi đã chốt | 8 dòng/8 khóa | 1250000 | 15000 | PASS fixture C18 |
| F | Upsert E17 nhưng khóa chỉ có document | 6 dòng/6 khóa đầy đủ còn lại | 0 | 2000 | HOLD, mất hai item |
| G | Output E17 bỏ F05 bằng 0 | 7 dòng/7 khóa | 1200000 | 14500 | HOLD dù hai tổng tiền đúng |
| H | Output E17 thay khóa F05 bằng một item khác cùng payload | 8 dòng/8 khóa | 1200000 | 14500 | HOLD, một thiếu và một thừa khóa |
| I | Join bỏ company khỏi predicate | 11 dòng/8 khóa | 2400000 | 26500 | HOLD, ba bản sao dư và thuộc tính sai |

Ca F giả định xử lý theo thứ tự của bảng fixture và giữ bản cuối cho khóa document. Đây là ví dụ toán học về mất grain, không phải dự đoán thứ tự ghi đè mà SAP bảo đảm khi input trùng target key. Trong thiết kế thật, cổng khóa phải chặn trường hợp này trước khi chạy.

Ca I nhân F01, F03, F04 vì cùng center C10 khớp cả company 0010 và 0020. Phần tăng là VND 1200000 và USD 12000. Không chỉ kiểm tăng dòng: output còn bị gán `INTERNATIONAL` cho chứng từ 0010.

### 5.4 Bảng đích hiện có dữ liệu ngoài phạm vi

Giả sử một bản target đang chứa thêm một dòng company `0020`. Source filter của flow vẫn chỉ chọn `0010`. Mô hình thay toàn bảng sẽ loại dòng 0020 dù nó không thuộc nguồn đang xét. Do đó, cổng ownership phải giữ HOLD trước hành động, ngay cả khi người thiết kế tin rằng output 0010 sẽ đúng.

Có hai lựa chọn thiết kế cần người chịu trách nhiệm quyết định, không phải lệnh trong bài:

- Tách đích riêng có hợp đồng chỉ phục vụ phạm vi cố định này và quản lý công bố kết quả theo quy trình.
- Giữ đích chung nhưng xây một chiến lược ghi theo phạm vi đã được tài liệu và tổ chức chấp thuận; chứng minh cả vùng thay đổi và vùng phải bất biến.

Không tự viết DELETE theo company vào flow để “sửa nhanh”. Đó là một thiết kế có tác động dữ liệu khác, cần kiểm quyền, tính đúng và phục hồi riêng. Bài chỉ giúp phát hiện sự thiếu căn cứ trong lựa chọn hiện tại.

## 6. Oracle trong bộ nhớ

Đoạn JavaScript sau tự chứa, không thư viện ngoài, không gọi mạng, không đọc/ghi file và không kết nối cơ sở dữ liệu. Nó kiểm hợp đồng fixture bằng số nguyên an toàn trong miền nhỏ của bài. Khi dữ liệu thực vượt miền số nguyên an toàn, phải dùng loại số/chế độ tính thích hợp; không đổi sang JavaScript Number rồi mặc nhiên tin tổng.

`expected17` và `expected18` được nhập từ bảng chuẩn. Hàm `transform` là đối tượng cần kiểm, không phải nguồn tạo oracle. Các hàm ghi chỉ tạo bản sao mảng; không mô phỏng transaction, durability, khóa đồng thời, quyền hoặc performance của SAP.

```javascript
'use strict';
const assert = (ok, name) => { if (!ok) throw new Error(name); };
const clone = x => structuredClone(x);
const canonical = x => Array.isArray(x) ? x.map(canonical) :
 (x!==null && typeof x==='object' ? Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])) : x);
const same = (a,b) => JSON.stringify(canonical(a)) === JSON.stringify(canonical(b));
const K = ['sourceSystem','client','ledger','company','fiscalYear','document','item'];
const key = r => JSON.stringify(K.map(k => r[k]));
const dimKey = r => JSON.stringify([r.sourceSystem,r.client,r.company,r.center]);
const base = {sourceSystem:'S4L',client:'100',ledger:'0L',fiscalYear:'2026'};
const f = (id,company,document,item,postingDate,center,currency,amountMinor,cut_id='C17') =>
 ({...base,id,company,document,item,postingDate,center,currency,amountMinor,cut_id});
const input17 = [
 f('F01','0010','000001','001','2026-11-03','C10','VND',1200000),
 f('F02','0010','000001','002','2026-11-03','C20','VND',-200000),
 f('F03','0010','000002','001','2026-11-06','C10','USD',12500),
 f('F04','0010','000002','002','2026-11-06','C10','USD',-500),
 f('F05','0010','000003','001','2026-11-10','C99','VND',0),
 f('F06','0010','000004','001','2026-11-12',null,'VND',350000),
 f('F07','0010','000005','001','2026-11-20','C20','VND',-150000),
 f('F08','0010','000006','001','2026-11-24','C30','USD',2500),
 f('F09_OUT','0020','000007','001','2026-11-24','C10','VND',900000),
 f('F10_OUT','0010','000008','001','2026-12-01','C10','VND',800000)
];
const d = (company,center,centerGroup) => ({sourceSystem:'S4L',client:'100',company,center,centerGroup});
const master = [d('0010','C10','OPERATIONS'),d('0010','C20','SUPPORT'),
 d('0010','C30','SALES'),d('0020','C10','INTERNATIONAL')];
const scope = r => r.sourceSystem==='S4L' && r.client==='100' && r.ledger==='0L' &&
 r.company==='0010' && r.fiscalYear==='2026' &&
 r.postingDate>='2026-11-01' && r.postingDate<'2026-12-01';
const output = (r,group,quality,batch) => ({...Object.fromEntries(K.map(k=>[k,r[k]])),
 postingDate:r.postingDate,sourceCenter:r.center,currency:r.currency,signedMinor:r.amountMinor,
 centerGroup:group,qualityCode:quality,cut_id:r.cut_id,rule_version:'RULE_TF07_1',load_batch:batch});
function validateFact(rows,cut) {
 const seen = new Set();
 for (const r of rows) {
  assert(K.every(k=>typeof r[k]==='string' && r[k].length>0),'INVALID_KEY');
  assert(!seen.has(key(r)),'DUPLICATE_FACT_KEY'); seen.add(key(r));
  assert(r.cut_id===cut,'WRONG_SOURCE_CUT');
  assert(['VND','USD'].includes(r.currency),'INVALID_CURRENCY');
  assert(Number.isSafeInteger(r.amountMinor),'INVALID_AMOUNT');
  assert(r.center===null || (typeof r.center==='string' && r.center.length>0),'INVALID_CENTER');
 }
}
function transform(input,refs,cut,batch) {
 const selected = input.filter(scope); validateFact(selected,cut);
 const dm = new Map();
 for (const r of refs) {
  assert([r.sourceSystem,r.client,r.company,r.center,r.centerGroup].every(x=>typeof x==='string'&&x.length>0),'INVALID_MASTER');
  assert(!dm.has(dimKey(r)),'DUPLICATE_MASTER_KEY'); dm.set(dimKey(r),r);
 }
 return selected.map(r=>{
  const m = r.center===null ? undefined : dm.get(dimKey(r));
  return output(r,m?m.centerGroup:'UNASSIGNED',r.center===null?'MISSING_CENTER':m?'MATCHED':'MISSING_MASTER',batch);
 });
}
// Oracle độc lập: không gọi transform để lập expected.
const e = (document,item,date,center,currency,minor,group,quality,cut,batch) =>
 ({...base,company:'0010',document,item,postingDate:date,sourceCenter:center,currency,
 signedMinor:minor,centerGroup:group,qualityCode:quality,cut_id:cut,rule_version:'RULE_TF07_1',load_batch:batch});
const expected17 = [
 e('000001','001','2026-11-03','C10','VND',1200000,'OPERATIONS','MATCHED','C17','PLAN_RUN_01'),
 e('000001','002','2026-11-03','C20','VND',-200000,'SUPPORT','MATCHED','C17','PLAN_RUN_01'),
 e('000002','001','2026-11-06','C10','USD',12500,'OPERATIONS','MATCHED','C17','PLAN_RUN_01'),
 e('000002','002','2026-11-06','C10','USD',-500,'OPERATIONS','MATCHED','C17','PLAN_RUN_01'),
 e('000003','001','2026-11-10','C99','VND',0,'UNASSIGNED','MISSING_MASTER','C17','PLAN_RUN_01'),
 e('000004','001','2026-11-12',null,'VND',350000,'UNASSIGNED','MISSING_CENTER','C17','PLAN_RUN_01'),
 e('000005','001','2026-11-20','C20','VND',-150000,'SUPPORT','MATCHED','C17','PLAN_RUN_01'),
 e('000006','001','2026-11-24','C30','USD',2500,'SALES','MATCHED','C17','PLAN_RUN_01')
];
const input18 = input17.filter(r=>r.id!=='F04').map(r=>({...r,cut_id:'C18',
 ...(r.id==='F02'?{amountMinor:-250000}:{}),...(r.id==='F06'?{center:'C10'}:{})}));
input18.push(f('F09','0010','000009','001','2026-11-26','C30','VND',100000,'C18'));
const expected18 = [
 e('000001','001','2026-11-03','C10','VND',1200000,'OPERATIONS','MATCHED','C18','PLAN_RUN_02'),
 e('000001','002','2026-11-03','C20','VND',-250000,'SUPPORT','MATCHED','C18','PLAN_RUN_02'),
 e('000002','001','2026-11-06','C10','USD',12500,'OPERATIONS','MATCHED','C18','PLAN_RUN_02'),
 e('000003','001','2026-11-10','C99','VND',0,'UNASSIGNED','MISSING_MASTER','C18','PLAN_RUN_02'),
 e('000004','001','2026-11-12','C10','VND',350000,'OPERATIONS','MATCHED','C18','PLAN_RUN_02'),
 e('000005','001','2026-11-20','C20','VND',-150000,'SUPPORT','MATCHED','C18','PLAN_RUN_02'),
 e('000006','001','2026-11-24','C30','USD',2500,'SALES','MATCHED','C18','PLAN_RUN_02'),
 e('000009','001','2026-11-26','C30','VND',100000,'SALES','MATCHED','C18','PLAN_RUN_02')
];
const totals = rows => {
 const t={VND:0,USD:0}; for(const r of rows) {
  assert(Object.hasOwn(t,r.currency),'BAD_TARGET_CURRENCY');
  assert(Number.isSafeInteger(r.signedMinor),'BAD_TARGET_AMOUNT'); t[r.currency]+=r.signedMinor;
  assert(Number.isSafeInteger(t[r.currency]),'UNSAFE_TOTAL');
 } return t;
};
function compare(expected,actual) {
 const em=new Map(),am=new Map();let duplicateCopies=0;
 for(const r of expected){assert(!em.has(key(r)),'BAD_ORACLE_DUPLICATE');em.set(key(r),r);}
 for(const r of actual){if(am.has(key(r)))duplicateCopies++;else am.set(key(r),r);}
 const missing=[...em.keys()].filter(k=>!am.has(k));
 const extra=[...am.keys()].filter(k=>!em.has(k));
 const changed=[...em.keys()].filter(k=>am.has(k)&&!same(em.get(k),am.get(k)));
 return {rows:actual.length,keys:am.size,duplicateCopies,missing:missing.length,extra:extra.length,
  changed:changed.length,totals:totals(actual),pass:!duplicateCopies&&!missing.length&&!extra.length&&!changed.length};
}
const append = (old,incoming) => clone([...old,...incoming]);
function upsert(old,incoming,k=key) {
 const m=new Map(old.map(r=>[k(r),clone(r)]));
 for(const r of incoming)m.set(k(r),clone(r));return [...m.values()];
}
const replaceSnapshot = incoming => clone(incoming);
const out17=transform(input17,master,'C17','PLAN_RUN_01');
const out18=transform(input18,master,'C18','PLAN_RUN_02');
assert(compare(expected17,out17).pass,'TRANSFORM17');
assert(compare(expected18,out18).pass,'TRANSFORM18');
assert(same(totals(out17),{VND:1200000,USD:14500}),'TOTAL17');
assert(same(totals(out18),{VND:1250000,USD:15000}),'TOTAL18');
const A=replaceSnapshot(out17),B=append(out17,out17),C=upsert(out17,out17),
 D=upsert(out17,out18),E=replaceSnapshot(out18),F=upsert([],out17,r=>r.document),
 G=out17.filter(r=>r.document!=='000003'),
 H=out17.map(r=>r.document==='000003'?{...r,item:'002'}:clone(r));
const selected17=input17.filter(scope);
const I=selected17.flatMap(r=>{
 const matches=master.filter(m=>r.center!==null&&m.sourceSystem===r.sourceSystem&&m.client===r.client&&m.center===r.center);
 return matches.length?matches.map(m=>output(r,m.centerGroup,'MATCHED','PLAN_RUN_01')):
 [output(r,'UNASSIGNED',r.center===null?'MISSING_CENTER':'MISSING_MASTER','PLAN_RUN_01')];
});
const cases={A:compare(expected17,A),B:compare(expected17,B),C:compare(expected17,C),
 D:compare(expected18,D),E:compare(expected18,E),F:compare(expected17,F),G:compare(expected17,G),
 H:compare(expected17,H),I:compare(expected17,I)};
assert(cases.A.pass&&cases.C.pass&&cases.E.pass,'POSITIVE_CASES');
assert(cases.B.rows===16&&cases.B.keys===8&&cases.B.duplicateCopies===8,'APPEND_DUPLICATES');
assert(same(cases.B.totals,{VND:2400000,USD:29000}),'APPEND_TOTALS');
assert(cases.D.rows===9&&cases.D.extra===1&&cases.D.changed===0&&!cases.D.pass,'STALE_KEY_REMAINS');
assert(same(cases.D.totals,{VND:1250000,USD:14500}),'UPSERT18_TOTALS');
assert(cases.F.rows===6&&cases.F.missing===2&&same(cases.F.totals,{VND:0,USD:2000}),'BAD_TARGET_PK');
assert(cases.G.rows===7&&cases.G.missing===1&&same(cases.G.totals,cases.A.totals),'MISSING_ZERO');
assert(cases.H.rows===8&&cases.H.missing===1&&cases.H.extra===1&&same(cases.H.totals,cases.A.totals),'WRONG_KEY_SAME_TOTALS');
assert(cases.I.rows===11&&cases.I.duplicateCopies===3&&same(cases.I.totals,{VND:2400000,USD:26500}),'OMIT_COMPANY');
function expectError(fn,label) {
 let got='';try{fn();}catch(e){got=e.message;}assert(got===label,'EXPECTED_'+label);
}
expectError(()=>transform([...input17,clone(input17[0])],master,'C17','PLAN_RUN_01'),'DUPLICATE_FACT_KEY');
expectError(()=>transform(input17,[...master,clone(master[0])],'C17','PLAN_RUN_01'),'DUPLICATE_MASTER_KEY');
expectError(()=>transform(input17.map((r,i)=>i===0?{...r,item:null}:r),master,'C17','PLAN_RUN_01'),'INVALID_KEY');
expectError(()=>transform(input17.map((r,i)=>i===0?{...r,currency:null}:r),master,'C17','PLAN_RUN_01'),'INVALID_CURRENCY');
expectError(()=>transform(input17.map((r,i)=>i===0?{...r,amountMinor:null}:r),master,'C17','PLAN_RUN_01'),'INVALID_AMOUNT');
expectError(()=>transform(input17,master,'C18','PLAN_RUN_02'),'WRONG_SOURCE_CUT');
const signWrong=out17.map(r=>r.document==='000001'&&r.item==='002'?{...r,signedMinor:200000}:clone(r));
assert(compare(expected17,signWrong).changed===1&&totals(signWrong).VND===1600000,'DOUBLE_SIGN');
const freshLabelOnly=out17.map(r=>({...r,cut_id:'C18',load_batch:'PLAN_RUN_02'}));
assert(!compare(expected18,freshLabelOnly).pass,'RELABEL_IS_NOT_REFRESH');
const foreign={...clone(expected17[0]),company:'0020',document:'999999',signedMinor:999000};
const sharedTarget=[...clone(out17),foreign];
const dedicatedScopeOK=rows=>rows.every(scope);
assert(!dedicatedScopeOK(sharedTarget),'SHARED_TARGET_PREFLIGHT_HOLD');
assert(!replaceSnapshot(out18).some(r=>key(r)===key(foreign)),'WHOLE_REPLACE_WOULD_REMOVE_FOREIGN');
const qualityCounts=rows=>rows.reduce((a,r)=>(a[r.qualityCode]=(a[r.qualityCode]||0)+1,a),{});
assert(same(qualityCounts(out17),{MATCHED:6,MISSING_MASTER:1,MISSING_CENTER:1}),'QUALITY17');
assert(same(qualityCounts(out18),{MATCHED:7,MISSING_MASTER:1}),'QUALITY18');
for(const [name,value] of Object.entries(cases))console.log(name,JSON.stringify(value));
console.log('ALL_SYNTHETIC_ASSERTIONS_PASSED');
```

### 6.1 Cách đọc output

Mỗi ca in số dòng, số khóa, bản sao dư, số khóa thiếu/thừa, số payload sai, tổng riêng currency và cờ pass. Phải đọc `pass` cùng phạm vi expected của ca. PASS ở A không nói gì về C18; PASS ở E không xóa lịch sử HOLD của D.

Cổng payload so cả các cột bằng chứng. Vì vậy, một dòng cũ còn sót không được xem là đúng chỉ vì amount giữ nguyên. Ở D, tám khóa được cập nhật từ E18 đều có đúng payload mới; ngoại lệ là một khóa thừa F04 mang C17. `changed=0` không có nghĩa không lỗi, bởi `extra=1` đã đủ giữ HOLD.

Với ca B, hàm so giữ bản đầu theo khóa để đọc payload và báo số bản sao dư riêng. Nó không âm thầm khử trùng actual rồi kết luận PASS. Không nên dùng `SELECT DISTINCT` trước phép kiểm uniqueness: làm vậy sẽ xóa bằng chứng lỗi nhận lại.

### 6.2 Các giới hạn cố ý

Oracle chưa kiểm:

- Dữ liệu thực có được đóng băng xuyên nhiều bảng ở cùng mốc hay không.
- SQL có được engine hiện hành chấp nhận và suy kiểu đúng không.
- Primary key thực, mapping đã deploy và quyền chạy của tenant.
- Việc ghi dở, rollback, giữ target khả dụng và thời điểm consumer có thể đọc.
- Watermark, retention và truyền delete của một nguồn Delta Capture thật.
- Tài nguyên, hiệu năng, contention và lịch nhiều flow.

Không gán tên các biến `C17`, `PLAN_RUN_01` hoặc cờ `pass` thành metric/ID chuẩn SAP. Kết quả chỉ xác nhận các giả định và ca tổng hợp được mã hóa trong đoạn kiểm.

## 7. Runbook thiết kế, vận hành và đọc lại bằng chứng

### 7.1 Trước thao tác trên giao diện

Trong môi trường được cấp quyền, người phụ trách sẽ cần một hồ sơ được duyệt gồm source/target, phạm vi, khóa, mapping, load mode, baseline và phương án phục hồi. Bài này chỉ lập hồ sơ đó.

Nếu một cột có dữ liệu nhạy cảm không cần cho sản phẩm, không đưa vào output để “phòng sau này dùng”. Nếu bảng nguồn có cơ chế bảo vệ hoặc loại object không được flow hỗ trợ, không tạo bản sao không kiểm soát để lách giới hạn. Nhờ người quản trị/chủ dữ liệu chọn một đường hợp lệ.

Quyền thiết kế không tự bao gồm quyền run hoặc schedule. Danh sách flow và run details trong monitor được giới hạn theo space và quyền; việc thấy object không có nghĩa được phép gây một lần ghi. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

### 7.2 Các điểm kiểm trong editor

Mỗi dòng là một bước kiểm của runbook, không phải yêu cầu thực hiện trong bài.

| Điểm | Cần đọc và ghi nhận | Câu hỏi ngăn nhầm đích |
|---|---|---|
| Mở Data Builder và đúng space | Tên kỹ thuật của flow và owner | Có đang ở đúng không gian thử nghiệm được duyệt? |
| Chọn View Transform | Graphical hay SQL, định nghĩa được duyệt | Đây là phần logic của đúng flow hay view độc lập khác? |
| Nguồn và tham số | Object, cut, filter, phiên bản tham chiếu | Hai input có đúng manifest không? |
| Output | Đủ cột, grain, kiểu, biểu thức dấu và cờ chất lượng | Có bỏ item hoặc currency không? |
| Target node | Existing/new target, schema, primary key | Tên tương tự có làm chọn nhầm bảng? |
| Mappings | Đọc từng cặp source→target | Automapping có map nhầm trường cùng kiểu không? |
| Flow properties | Load Type và các settings thực sự có hiệu lực | Có nhầm Initial Only với replacement không? |
| Save/Deploy boundary | Bản thiết kế, bản runtime, nguồn/đích phụ thuộc | Một thay đổi draft chưa deploy có bị dùng để giải thích run cũ? |

Không coi screenshot một góc node đủ chứng minh mapping toàn bảng. Một danh sách mapping có thể được kiểm lại bởi người thứ hai hữu ích hơn ảnh canvas chỉ hiện tên node.

### 7.3 Kiểm vận hành không thay đọc dữ liệu

Trong một lần chạy thực được phép, hồ sơ cần nối đúng run với cấu hình và target, thời gian quan sát, trạng thái và metric có sẵn. Metric transformation flow có thể mô tả số record được ghi và số active record trước/sau, nhưng các đại lượng không đồng nghĩa “số khóa nghiệp vụ đúng”. Cần đọc ý nghĩa theo runtime và trường có thực tế xuất hiện. [SAP: Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md)

Ví dụ: một metric ghi nhận tám record được ghi không phân biệt ca C và D theo hợp đồng ảnh mới. Ca D vẫn có thể ghi tám dòng mới rồi để lại một dòng cũ. Ngược lại, record count không quan sát được phải ghi **chưa có bằng chứng**, không điền 0.

Bộ đọc lại target cần bao phủ:

1. Count vật lý trong và ngoài phạm vi.
2. Khóa null/rỗng, số khóa phân biệt và bản sao dư.
3. Thiếu/thừa khóa theo hai chiều so với expected cùng cut.
4. Sai payload theo từng khóa: số tiền, currency, ngày, center, nhóm, cờ và cột bằng chứng.
5. Tổng có dấu theo currency; thêm nhóm nghiệp vụ khi đó là phần sản phẩm.
6. Ngoại lệ phân nhóm có owner và kết luận riêng.
7. Cut và thời điểm consumer đọc; không dùng giờ chạy thay mốc dữ liệu.

Ở quy mô thật, có thể tổ chức phép kiểm read-only ngay nơi dữ liệu được quản lý, thay vì kéo toàn bảng về máy. Tuy nhiên, chỉ lấy mẫu hoặc chỉ so checksum không đủ thay hợp đồng khóa và ngữ nghĩa. Bộ fixture nhỏ cho phép kiểm từng dòng để nhìn rõ lỗi.

### 7.4 Chưa đủ bằng chứng thì bàn giao thế nào?

Không có lỗi runtime nhưng không đọc được target do thiếu quyền: ghi `RUNTIME_REPORTED_COMPLETED`, `TARGET_READBACK=UNVERIFIED`, consumer HOLD. Không xin quyền rộng hơn mức cần thiết; chỉ rõ phép đọc tối thiểu và người có thể cung cấp kết quả.

Có kết quả target đúng E17 nhưng chưa nối được version/run: ghi `DATA_SAMPLE_MATCHES_E17`, `RUN_ASSOCIATION=UNKNOWN`. Điều đó không chứng minh flow vừa tạo đã ghi bảng, vì có thể target đã có cùng dữ liệu từ trước.

Run bị ngắt giữa chừng: giữ hồ sơ trạng thái hiện tại, phạm vi và dữ liệu quan sát được, không tự giả định bảng rỗng hoặc đã rollback. Đề xuất phục hồi phải dựa trên tài liệu đúng loại flow/runtime và thẩm quyền vận hành. Bài này không cung cấp lệnh restart, xóa hoặc reset nào.

### 7.5 Khi chuyển sang delta hoặc đổi target

Đó không còn chỉ là đổi một ô của bài Initial Only. Cần bổ sung chứng minh baseline, khả năng nguồn/đích, cột kỹ thuật thay đổi, truyền delete, ảnh hưởng tham chiếu và thử chạy lại. SAP có watermark cho transformation flow nạp delta; reset có tác động và không phải thao tác chẩn đoán vô hại. [SAP: Watermarks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/watermarks-890897f.md)

Trong tình huống tổng hợp, nếu trỏ một cơ chế chỉ gửi thay đổi sang bảng mới rỗng, các dòng không thay đổi không tự xuất hiện. Phải có kế hoạch baseline mới được duyệt. Không nói “tạo target mới là nhận lại toàn bộ” khi chưa kiểm hành vi cụ thể.

Sự thay đổi danh mục cũng phải được xem xét: nếu chỉ giao dịch đổi mới kích hoạt xử lý, một cập nhật nhóm trung tâm không nhất thiết làm mọi dòng cũ được tính lại. Muốn nghiệm thu báo cáo phân nhóm tại mốc mới, phải chứng minh đúng danh mục được áp dụng cho toàn bộ sản phẩm yêu cầu, không chỉ đúng các dòng vừa nạp.

## 8. Sản phẩm mẫu và quyết định bàn giao

### 8.1 Kịch bản đầu-cuối

Nhóm báo cáo muốn bảng chi tiết tháng 11 của company 0010. Người thiết kế nhận C17/C17_REF, viết hợp đồng khóa và giữ ngoại lệ, dựng transform, đối chiếu output với E17. Sau đó họ phân tích target chuyên biệt và ba mô hình ghi trong bộ nhớ.

Kết quả A/C cho phép ghi PASS cho logic và mô hình nhận lại C17 theo giả định của fixture. Tuy nhiên, sản phẩm phân nhóm vẫn còn F05/F06 chưa đủ dữ liệu, và SAP runtime chưa được thực hiện. Khi C18 đến, D cho thấy upsert không đủ giữ hợp đồng ảnh hiện tại; E18 là chuẩn mới, không được lấy E17 rồi đổi nhãn để đạt.

Bộ sản phẩm nộp gồm hợp đồng, mapping, ma trận A–I, output oracle, hai manifest và một biên bản có kết luận phân tầng.

### 8.2 Vì sao chọn các quyết định này?

| Quyết định | Lý do | Sai lầm được ngăn |
|---|---|---|
| Giữ grain dòng và đủ bảy trường khóa | Hai item cùng chứng từ đều là giao dịch hợp lệ | Ghi đè theo document; thêm load_batch vào khóa để che lặp |
| Left join và giữ mã nguồn/cờ chất lượng | Giữ chứng từ dù thiếu phân nhóm, đồng thời không che nguyên nhân | Mất dòng 0 hoặc khoản âm vì inner join; coi mọi UNASSIGNED là cùng một lỗi |
| Oracle C17/C18 nhập độc lập | Cùng count vẫn có thể là hai tập khóa khác nhau | Lấy output của chính transform làm chuẩn cho nó |
| Phân tích target trước load mode | Tập nguồn đầy đủ không tự quyết định trạng thái cuối của đích | Dòng cũ còn sót sau upsert; thay toàn bộ bảng chia sẻ |
| Tách PASS dữ liệu, chất lượng và runtime | Một cổng đạt không tạo bằng chứng cho cổng chưa kiểm | Tuyên bố đã nạp SAP khi mới chạy mô hình trong bộ nhớ |

### 8.3 Biên bản mẫu

```text
Artifact: LAB_TF07 / SYNTHETIC / DESIGN_AND_IN_MEMORY_ONLY
Scope: S4L; client100; ledger0L; company0010; fiscalYear2026;
       postingDate [2026-11-01, 2026-12-01)
Source manifest: C17 + C17_REF
Rule label: RULE_TF07_1
Planned batch label: PLAN_RUN_01 (not an SAP run ID)
Output grain: full document item key (7 fields)
Expected: 8 rows; 8 keys; VND=1200000; USD=14500 minor
Observed in-memory case A/C: expected matched
Missing/extra/duplicateCopies/changed: 0/0/0/0
Enrichment exceptions: F05 MISSING_MASTER; F06 MISSING_CENTER
Decision logic and in-memory write model: PASS for C17 only
Decision grouped-report readiness: HOLD pending reference-quality acceptance
SAP runtime / deployed mapping / real target readback: NOT_EXECUTED
Consumer publication: NOT_AUTHORIZED by this artifact
Next evidence: authorized runtime version/run/target association and readback;
               agreed owner resolution for F05/F06; scope-safe write plan.
```

Biên bản C18 phải có expected mới và không được ghi đè kết luận C17. Nếu áp mô hình D, ghi thừa F04 và USD thiếu 500 so với E18; nếu áp mô hình E trên bản sao trong bộ nhớ, ghi PASS fixture C18, không tuyên bố đã thay target SAP an toàn.

### 8.4 Nhánh ngoại lệ

- **Target chưa rõ có dùng chung không:** HOLD trước ghi, không dùng phép lọc source làm bảo đảm vùng đích khác bất biến.
- **Master trùng:** dừng trước join; không đổi cardinality hoặc DISTINCT để hết tăng dòng.
- **Không có snapshot nguồn cùng cut:** UNKNOWN về đối chiếu đầy đủ; không sửa expected theo đích vừa xem.
- **Có count/tổng đúng nhưng mất F05:** HOLD vì thiếu khóa; dòng bằng 0 vẫn thuộc sản phẩm.
- **Run xanh nhưng không đọc được target:** giữ trạng thái runtime và dữ liệu tách nhau, không công bố sạch.
- **Chất lượng phân nhóm chưa được chấp nhận:** có thể PASS bảo toàn chứng từ, nhưng báo cáo theo nhóm vẫn HOLD.

### 8.5 Tiêu chí nghiệm thu của bộ sản phẩm

Bảng dưới khép kín chuỗi hợp đồng → mapping → output → mô hình ghi → readback → bàn giao. Người rà soát dùng cùng manifest cho expected và actual; các hàng là ca độc lập.

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận bắt buộc |
|---|---|---|
| C17/C17_REF, target chuyên biệt và mapping 16 cột | Transform rồi so E17 theo bảy trường khóa và mọi payload | 8 dòng/8 khóa, 0 thiếu/thừa/lặp/sai; VND1200000/USD14500 minor; PASS logic C17 |
| E17 đã tồn tại, nhận lại đúng E17 | So append B và upsert đúng khóa C riêng biệt | B có 16 dòng, 8 bản sao dư và HOLD; C vẫn 8 dòng/8 khóa, PASS riêng mô hình C17 |
| Target E17, incoming E18 cùng hợp đồng ảnh hiện tại | Upsert đúng khóa và so với E18 độc lập | D còn F04, 9 dòng và USD14500 thay vì 15000; HOLD dù ghi tám dòng incoming |
| Output mất hoặc đổi khóa F05 bằng 0 | So hai chiều tập khóa, không chỉ count và tổng tiền | G thiếu một khóa; H thiếu một/thừa một; cả hai HOLD dù tổng không đổi |
| Target còn company0020 hoặc runtime target chưa xác minh | Xét vùng bất biến, owner và liên kết version–run–target | HOLD trước ghi; không xem source filter là phạm vi xóa target, không dùng draft để lấp khoảng trống |
| E17 khớp nhưng F05/F06 chưa có nhóm được chấp nhận | Tách bảo toàn chi tiết, chất lượng phân nhóm và runtime | PASS fixture chi tiết; readiness phân nhóm HOLD; SAP runtime NOT_EXECUTED, chưa cho phép công bố |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả trong tình huống | Cách sửa ở cấp thiết kế |
|---|---|---|
| Cho rằng Initial Only nghĩa là thay đúng ảnh target | Ca D còn F04 dù đã đọc C18 đầy đủ | Ghi riêng load type nguồn và chiến lược trạng thái đích |
| Bật thay toàn bộ cho bảng dùng chung | Dòng 0020 có thể bị loại ngoài ý định | Kiểm ownership/audience; chọn đích chuyên biệt hoặc phương án theo phạm vi đã được duyệt |
| Chỉ dùng document làm PK | Ca F mất hai item, tổng đổi mạnh | Chốt grain và bảy trường khóa, chặn trùng trước ghi |
| Thêm batch vào khóa bảng hiện tại | Lần nhận lại trở thành dòng mới | Tách lineage khỏi khóa; thiết kế lịch sử riêng nếu thật sự cần |
| Tin automapping vì cột cùng kiểu | Currency/amount/center có thể map sai ngữ nghĩa | Đọc lại từng cặp và so output theo khóa/payload |
| Join theo center nhưng bỏ company | Ca I có 11 dòng, gán nhầm INTERNATIONAL | Dùng đủ miền định danh và kiểm tính duy nhất hai phía |
| Loại NULL ở phía master sau LEFT JOIN | Mất F05/F06, số tổng có thể vẫn có vẻ hợp lý | Giữ ngoại lệ, cờ phân biệt và cổng chất lượng riêng |
| Nhân dấu lần nữa theo debit/credit | F02 trở thành +200000, VND lên 1600000 | Xác nhận hợp đồng số tiền đã có dấu |
| Dùng DISTINCT để “sửa” nhận lại | Xóa bằng chứng bản sao và có thể mất giao dịch hợp lệ | Báo duplicateCopies; xử lý theo khóa và quy tắc được chấp nhận |
| Đổi cut_id của dữ liệu cũ thành cut mới | Target có nhãn mới nhưng payload/khóa cũ | Nối manifest và readback thật, so E18 độc lập |
| Đồng nhất Completed với dữ liệu sạch | Không bắt khóa thừa, thiếu dòng 0 hoặc sai phân nhóm | Tách runtime, toàn vẹn và chất lượng |
| Reset watermark hoặc xóa target để thử | Tác động ngoài phạm vi bài và mất bằng chứng | Dừng ở đề xuất, yêu cầu người có thẩm quyền xét tác động/phục hồi |

## Bài thực hành

Chỉ tính trên giấy hoặc chạy JavaScript trong bộ nhớ. Các ca độc lập, không thực hiện thao tác SAP.

### Bài 1. Chốt output và mapping

**Đầu vào:** C17/C17_REF ở mục 3. Đích đề xuất có primary key `document`, company kiểu Integer, signedMinor kiểu Decimal(23,0), không có currency.

**Yêu cầu:** Chỉ rõ ít nhất bốn điều khiến đề xuất không đáp ứng hợp đồng, vẽ mapping sửa trên giấy và nêu vì sao không thể chỉ thêm load_batch vào khóa. Không thay schema thật.

### Bài 2. Chạy lại cùng ảnh

**Đầu vào:** Target trong bộ nhớ đã có E17. Nhận lại đúng E17, cùng cut và batch.

**Yêu cầu:** Tính count vật lý, số khóa, bản sao dư và hai tổng của append; so với upsert đúng khóa. Viết một câu kết luận có giới hạn bằng chứng.

### Bài 3. Ảnh mới và khóa vắng

**Đầu vào:** Target E17, incoming E18. Không có thông điệp delete riêng, chỉ có hai ảnh đã nêu.

**Yêu cầu:** Tính trạng thái sau upsert đầy đủ khóa; chỉ rõ khóa thừa và chênh lệch từng currency so với E18. Giải thích vì sao tám record ghi mới không chứng minh target có tám record cuối đúng. Nêu điều kiện phải kiểm trước đề xuất thay toàn ảnh.

### Bài 4. Tổng đúng nhưng chưa đúng sản phẩm

**Đầu vào:** Ca G bỏ F05 hoặc ca H thay item của F05 thành 002, giữ nguyên mọi trường khác. Hai ca độc lập.

**Yêu cầu:** Tính count, missing/extra và tổng; nêu phép kiểm còn bắt lỗi. Phân biệt PASS bảo toàn chi tiết với khả năng dùng báo cáo phân nhóm có UNASSIGNED.

### Bài 5. Target chung và bằng chứng runtime

**Đầu vào:** Target còn một dòng 0020/VND999000. Editor draft chọn target chuyên biệt nhưng không có bằng chứng đó là bản runtime đã dùng. Monitor chỉ cho biết một run Completed; chưa đọc được target.

**Yêu cầu:** Viết biên bản ngắn có ba cổng tác động, phiên bản và dữ liệu. Chỉ ra điều còn thiếu và người cần cung cấp, không đề xuất thử xóa, deploy, reset hoặc xin quyền quản trị rộng.

### Bài 6. Phát hiện hai lỗi mapping

**Đầu vào:** Từ E17, biến thể X đổi signedMinor của F02 thành +200000; biến thể Y đổi centerGroup của F01 thành INTERNATIONAL nhưng giữ khóa/số tiền. Hai ca độc lập.

**Yêu cầu:** Tính VND/USD, số payload sai và kết luận. Nêu vì sao chỉ đối chiếu count/khóa không đủ.

<details>
<summary>Đáp án gợi ý cho sáu bài</summary>

**Bài 1.** Thiếu system/client/ledger/company/fiscalYear/item trong khóa; document không duy nhất theo grain. Company kiểu Integer làm mất biểu diễn 0010. Thiếu currency khiến signedMinor mất đơn vị. Thiếu cờ/mã center/cut và bằng chứng theo hợp đồng khiến không thể giải thích output đầy đủ. Cần map 16 cột như mục 4.3, với bảy cột khóa; giữ company String(4), currency String(3). Thêm batch vào khóa làm cùng giao dịch ở batch mới có khóa khác; đó là đổi grain, không sửa tính đúng bảng hiện tại.

**Bài 2.** Append: 16 dòng, 8 khóa, 8 bản sao dư; VND2400000, USD29000 minor; HOLD. Upsert đúng khóa trong mô hình: 8 dòng/8 khóa, không dư, VND1200000/USD14500; PASS fixture C17. Không suy kết quả đó thành exactly-once hoặc recovery bảo đảm của SAP.

**Bài 3.** Upsert có 9 dòng/9 khóa, còn F04=`000002/002` từ C17. VND1250000 đúng E18, USD14500 thấp hơn E18 500 vì còn khoản -500. Tám dòng incoming đã cập nhật/thêm nhưng không loại khóa vắng. Trước thay toàn ảnh phải có đích chuyên biệt/phạm vi được chốt, owner/consumer, trạng thái hiện tại, phương án gián đoạn/phục hồi và cấu hình được duyệt; không dùng source filter làm bảo đảm chỉ xóa một phần target.

**Bài 4.** G: 7 dòng/7 khóa, thiếu1, thừa0; H:8 dòng/8 khóa, thiếu1, thừa1; cả hai tổng vẫn VND1200000/USD14500. Kiểm tập khóa hai phía giữ HOLD. Khi E17 đầy đủ khớp, bảo toàn chi tiết có thể PASS fixture nhưng F05/F06 vẫn chưa có phân nhóm thật; readiness theo nhóm phụ thuộc chính sách chấp nhận ngoại lệ, không tự đồng nghĩa PASS.

**Bài 5.** Tác động HOLD: chưa chứng minh vùng 0020 được giữ hoặc target thực sự tách biệt. Phiên bản UNKNOWN: cần người có quyền cung cấp liên kết định nghĩa được duyệt–bản triển khai–run–target, không dùng draft. Dữ liệu UNVERIFIED/HOLD: cần phép đọc target hợp lệ theo đúng cut và bộ kiểm khóa/payload/currency, kể cả vùng ngoài phạm vi phải bất biến. Completed chỉ được ghi là trạng thái runtime được báo cáo. Owner flow/target và người được phép đọc cung cấp bằng chứng tối thiểu; không bịa Run ID hay kết luận đã ghi an toàn.

**Bài 6.** X: VND1600000, USD14500, sai payload1, tăng VND400000 do -200000 thành +200000; HOLD. Y: VND1200000/USD14500 không đổi, count/khóa không đổi, sai payload1; HOLD thuộc tính phân nhóm. Count/khóa đúng chỉ chứng minh một phần hình dạng, không chứng minh nội dung từng khóa.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn, tập trung vào ý nghĩa của thiết kế và bằng chứng, trước khi mở đáp án.

1. Vì sao bảng đích rỗng nhận đúng tám dòng ở lần đầu chưa chứng minh flow có thể chạy lại an toàn?
2. Load Type Initial Only trả lời câu hỏi nào, và không trả lời câu hỏi nào về trạng thái cuối của target?
3. F05 và F06 đều có centerGroup UNASSIGNED. Tại sao vẫn phải giữ sourceCenter và hai qualityCode khác nhau?
4. Khi đối chiếu D với E18, changed=0 nhưng extra=1. Vì sao đó vẫn là lỗi, và việc chỉ kiểm các khóa incoming bỏ sót điều gì?
5. Nếu chỉ xem tổng VND/USD mà không xem cut, payload và khóa, những dạng sai nào trong bài có thể bị che? Nêu ít nhất hai dạng độc lập.
6. Bằng chứng nào phân biệt một target đã có đúng dữ liệu từ trước với target do đúng flow và đúng bản triển khai vừa ghi? Completed hoặc preview riêng lẻ có đủ không?
7. Khi đổi một flow Initial and Delta sang target mới rỗng, tại sao không được mặc nhiên nói target mới sẽ nhận đủ dữ liệu nền? Có được dùng reset như phép thử vô hại không?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Với target rỗng, append, upsert và thay ảnh đều có thể tạo E17. Khác biệt chỉ bộc lộ khi nhận lại cùng ảnh hoặc nhận ảnh mới có khóa vắng; cần thử riêng hai chiều đó và đọc toàn target, không suy từ lần đầu.

**Câu 2.** Nó mô tả việc đọc toàn bộ tập nguồn đủ điều kiện của lần chạy, không tự quy định rằng đích trở thành một bản sao thay thế hoàn chỉnh. Chiến lược ghi, primary key, dữ liệu đang có và khóa vắng phải xét riêng; D là phản ví dụ có khóa cũ còn sót.

**Câu 3.** F05 có C99 nhưng thiếu bản master, còn F06 thiếu mã ngay tại nguồn. Cùng nhãn trình bày không có nghĩa cùng nguyên nhân hoặc cùng chủ xử lý; giữ raw/cờ riêng giúp sửa đúng nơi và không biến giá trị đoán thành tham chiếu đã xác nhận.

**Câu 4.** changed chỉ so payload của khóa xuất hiện ở cả expected lẫn actual. F04 nằm ngoài E18 nên bị bắt ở extra, không ở changed; chỉ kiểm incoming sẽ bỏ qua dòng cũ còn ở target. Tổng USD thấp hơn chuẩn 500 càng cho thấy tác động của khoản âm còn sót.

**Câu 5.** G mất dòng 0, H thay một khóa có cùng payload, hoặc Y đổi centerGroup nhưng giữ tiền đều có thể giữ tổng C17. Đổi nhãn cut/batch của dữ liệu cũ cũng không tạo ra ảnh mới. Phải so cả tập khóa, thuộc tính nghiệp vụ, metadata và manifest độc lập, không chỉ các số tổng.

**Câu 6.** Cần nối định nghĩa được duyệt với bản runtime đã triển khai, đúng flow/run/target và readback tại mốc được kiểm; bằng chứng phải trong phạm vi quyền hợp lệ. Completed chỉ là trạng thái chạy được báo cáo, preview chỉ là kết quả của một ngữ cảnh thiết kế, nên từng cái riêng lẻ không chứng minh quan hệ nhân quả đó.

**Câu 7.** Theo tài liệu target, đổi target của Initial and Delta chỉ chuyển delta tiếp theo; các dòng không thay đổi có thể chưa được gửi vào bảng mới. Cần kế hoạch baseline được duyệt và đối chiếu đủ, không tự reset để thử: reset watermark có tác động dữ liệu và bằng chứng, chưa được bài cho phép thực hiện.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng chốt standard space/HANA, manifest, phạm vi system/client/ledger/company/năm/ngày và grain dòng.
- [ ] Bảy trường khóa giữ dạng chuỗi và số 0 đầu; load_batch/cut không bị dùng để che nhân bản current.
- [ ] Nguồn có khóa duy nhất, amount/currency hợp lệ; master duy nhất theo đủ system/client/company/center.
- [ ] Filter dùng đúng cut và khoảng ngày nửa mở; left join giữ F05/F06 với sourceCenter và qualityCode riêng.
- [ ] Mapping 16 cột được đọc từng cặp, đúng kiểu/đơn vị/nullability/PK; tương thích kỹ thuật không thay kiểm ngữ nghĩa.
- [ ] Load Type và cách ghi được ghi riêng; biết nội dung hiện có và owner/consumer target trước khi xét lựa chọn.
- [ ] Target dùng chung và vùng ngoài phạm vi có cổng bảo toàn; source filter không bị coi là phạm vi Delete All Before Loading.
- [ ] Expected C17/C18 độc lập, cùng cut với actual; kiểm thiếu/thừa/lặp/sai payload, dòng 0 và tổng từng currency.
- [ ] Các ca nhận lại và ảnh mới được thử riêng; D giữ HOLD vì khóa F04 cũ, không coi tám record đã ghi là đủ.
- [ ] Cấu hình duyệt–runtime–run–target nối được bằng bằng chứng; phần chưa quan sát ghi UNKNOWN/NOT_EXECUTED, không bịa ID.
- [ ] PASS bảo toàn chi tiết tách khỏi chất lượng phân nhóm và quyền công bố; F05/F06 có owner và điều kiện mở lại.
- [ ] Hồ sơ giữ lịch sử C17/C18, giới hạn oracle và phương án phục hồi được duyệt; không chứa dữ liệu thật, bí mật hoặc tuyên bố đã chạy SAP.

## 9. Ghi nhớ khi chuyển từ bài học sang hệ thống thật

Một transformation flow được thiết kế tốt có thể giải thích được từ chứng từ đến dòng target, không chỉ từ node nguồn đến node đích. Hãy luôn nêu riêng:

- Tập nguồn và mốc dữ liệu được dùng.
- Grain, khóa và quy tắc biến đổi.
- Schema/mapping và tác động của chế độ ghi lên target hiện có.
- Cấu hình thiết kế so với bản triển khai và lần chạy thực.
- Kết quả đọc lại, các ngoại lệ và giới hạn bằng chứng.

Bài hoàn tất ở khả năng dựng và kiểm một phương án, không phải ở việc đã tạo hay chạy flow SAP. Nếu dùng để chuẩn bị sandbox thật, mọi thao tác ghi, cấp quyền, deploy, run, schedule, đổi target hoặc reset vẫn phải được người có thẩm quyền chấp thuận và kiểm theo tài liệu đúng release.

## Tài liệu tham khảo

Nguồn SAP chính thức dưới đây được mở và đối chiếu ngày **17/12/2026**. Tài liệu cloud có thể thay đổi; khi áp dụng cần kiểm phiên bản, storage type, source/target và quyền thực tế. Các bảng C17/C18, ngưỡng, nhãn chất lượng, mã run kế hoạch và oracle là thiết kế riêng của bài, không phải fixture hay bảo đảm mặc định từ SAP.

1. [Creating a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md): cấu trúc flow, nguồn/đích và load type.
2. [Create or Add a Target Table to a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md): mapping và tác động tùy chọn ghi vào bảng đích.
3. [Create a Graphical View in a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-graphical-view-in-a-transformation-flow-c65e37c.md): editor transform và điều kiện tham số/nguồn.
4. [Create an SQL View in a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-an-sql-view-in-a-transformation-flow-775e0ab.md): cấu trúc SQL/output và vòng đời cùng flow.
5. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt design-time và runtime.
6. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): quan sát flow/run theo space và quyền.
7. [Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md): ý nghĩa các số đếm và metric theo runtime.
8. [Watermarks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/watermarks-890897f.md): phạm vi theo dõi delta và tác động của reset.

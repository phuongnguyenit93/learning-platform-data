# Kiểm tra đường chia sẻ dữ liệu có giữ đúng phạm vi quyền

> **Trọng tâm bài học:** Đường chia sẻ chỉ đạt hợp đồng khi đúng người nhận đúng tập chứng từ, nhóm báo cáo và entity phụ trợ tại cùng phiên bản quyền. **Nguyên tắc cốt lõi:** Kiểm availability của object riêng với phạm vi payload được phép, dùng expected độc lập theo persona và giữ HOLD khi context hoặc readback còn thiếu.

## Mục tiêu học tập

- Phân biệt Share liên space, expose cho consumer, quyền object và phạm vi dòng được nhận.
- Thiết kế manifest nối technical object, route, identity, data cut, policy và definition cùng lần quan sát.
- Tính expected theo persona, khóa đầy đủ, nhóm scope–currency và số record quyền mà không trộn grain.
- Kiểm chứng detail, summary và member phụ trợ bằng khóa/payload, dòng 0 và tổng riêng từng currency.
- Phát hiện quyền chéo, common-mode, policy cũ và lỗi đọc mà count hoặc grand total không chỉ ra.
- Lập hồ sơ PASS/HOLD/UNKNOWN có owner và điều kiện kiểm lại, tách fixture khỏi enforcement và phát hành thật.

Một view trong space nguồn có biểu tượng bảo vệ chưa đủ để kết luận báo cáo ở space nhận chỉ hiển thị dữ liệu đúng người. Cần biết đối tượng nào thực sự được chia sẻ, ai là danh tính có hiệu lực tại điểm đọc, lớp phía sau đã biến đổi gì và bằng chứng đang thuộc phiên bản quyền nào. Hai người cùng thấy tổng bằng 0 vẫn có thể ở hai tình huống hoàn toàn khác: một người có hai chứng từ bù trừ, người kia không được nhận bất kỳ dữ liệu nghiệp vụ nào.

Bài thuộc chương **Quyền và tác vụ Datasphere** của **SAP_DATA_ANALYTICS**. Phạm vi module là xây dựng và kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu từ chứng từ SAP, gồm trích xuất CDS, mô hình hóa trong Datasphere và BW/4HANA, khai thác SAP Business Data Cloud và SAP Analytics Cloud, kiểm tra phân quyền và đối chiếu với nguồn. Ở đây chỉ xét một phần của chuỗi đó: bảo toàn phạm vi quyền khi sản phẩm dữ liệu đi qua ranh giới space và được một consumer sử dụng.

**Ranh giới bài học:** Tên space, persona, object, chứng từ, số tiền và biên bản đều tổng hợp. Mã JavaScript chỉ tạo mảng, lọc và so sánh trong bộ nhớ. Không có tài khoản thật, kết nối SAP, HTTP, SQL thực thi, thao tác Share, export, thay quyền hoặc deploy. Các mục mô tả kiểm chứng thật là yêu cầu bằng chứng cho người có quyền trong quy trình được duyệt, không phải chỉ thị thực hiện trên tenant. Không dùng tài khoản khác hoặc mở rộng quyền để làm cho một phép kiểm trở nên thành công.

## 1. Tách bốn câu hỏi trước khi đánh giá đường chia sẻ

### 1.1 Được thấy object không đồng nghĩa được thấy mọi dòng

Một hồ sơ cần trả lời bốn câu riêng:

| Câu hỏi | Nội dung phải xác định | Bằng chứng không đủ nếu đứng riêng |
|---|---|---|
| Được dùng đối tượng nào? | Technical ID, space nguồn/nhận, loại object và phiên bản có hiệu lực | Cùng business name hoặc nhìn thấy object trong danh sách |
| Được dùng với quyền ai? | Danh tính consumer có hiệu lực và hồ sơ cho phép tương ứng | Người thiết kế có thể preview hoặc kết nối kiểm tra thành công |
| Được nhận tập nào? | Khóa scope, tập chứng từ, thuộc tính và các phép tổng hợp được phép | Một grand total, bộ lọc company trên màn hình |
| Bằng chứng thuộc lúc nào? | Cut dữ liệu, phiên bản quyền, phiên bản định nghĩa và lần quan sát | Giờ chụp màn hình hoặc nhãn Deployed chưa nối với phép đọc |

Quyền dùng công cụ, quyền đọc object, quyền đọc dòng và quyền đưa kết quả ra một audience khác không được thay thế cho nhau. Một nhà mô hình có nhiệm vụ kỹ thuật ở space nguồn không phải persona dùng để ký nghiệm thu quyền của nhân viên công ty A tại space nhận. Ngược lại, một request bị từ chối vì thiếu quyền đọc object không chứng minh rằng tiêu chí company của DAC đã được cấu hình đúng.

SAP phân biệt các mức của privilege **Data Warehouse Consumption**; quyền Read phục vụ đối tượng được expose khác với mức Execute có phạm vi làm việc rộng hơn trong Data Builder. Vì vậy, tên role hoặc kết quả của một người thiết kế không thay cho hồ sơ quyền người tiêu thụ. Bài không yêu cầu cấp thêm bất kỳ privilege nào. [SAP: Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md)

### 1.2 Ranh giới được chọn trong bài

Tình huống chính dùng **standard space, storage SAP HANA**, với view giao dịch đã có DAC trước khi chia sẻ sang space tiêu thụ. Không áp dụng mô tả này cho file space, Delta Sharing, bản sao xuất ra tệp hay mọi loại client.

Tài liệu DAC của SAP nêu phạm vi bảo vệ theo dòng và lưu ý ranh giới tin cậy của space nguồn; không được lấy kiểm thử nội bộ của người có vai trò mô hình hóa làm bằng chứng duy nhất cho bảo vệ người tiêu thụ bên ngoài space. DAC trong tài liệu này cũng không hỗ trợ file spaces. Thiết kế cần tách người bảo trì dữ liệu/quyền khỏi audience nhận sản phẩm. Không tìm hoặc minh họa cách vượt ranh giới bảo vệ. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

### 1.3 Chia sẻ liên space khác expose ra công cụ

Có hai cạnh cần ghi tên rõ:

- **Share liên space:** một đối tượng được space khác sử dụng làm nguồn, trong tenant và loại đối tượng được hỗ trợ.
- **Consumption ngoài space:** một đối tượng được client hỗ trợ tiêu thụ, với identity, connection type và quyền tương ứng.

Tài liệu chia sẻ của SAP minh họa dùng protected view thay vì đưa bảng giao dịch nhạy cảm sang space nhận; view xây trên protected shared view kế thừa bảo vệ theo dòng. Các entity liên kết phục vụ dimension/text/hierarchy phải được xem xét đúng dependency. Không vì thiếu nhãn hay value help mà tự chia sẻ thêm nguồn raw hoặc toàn bộ nguồn quyền. [SAP: Sharing Entities and Task Chains to Other Spaces](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Creating-Finding-Sharing-Objects/sharing-entities-and-task-chains-to-other-spaces-64b318f.md)

Bảng expose của SAP phân biệt analytic model, perspective và view; SAC live sử dụng analytic model theo đường được hỗ trợ, trong khi view có những đường tiêu thụ khác. Một ảnh CSV không phải bằng chứng rằng SAC live đang đánh giá cùng identity. Ở bài này, xuất tệp chỉ được nhắc như một bề mặt phải có phê duyệt riêng; không tạo hoặc gửi tệp. [SAP: Exposing Data For Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/exposing-data-for-consumption-40ec77e.md)

## 2. Hợp đồng SHARE-06: cái gì được giữ qua từng cạnh

### 2.1 Sản phẩm và cấu trúc logic

Nhóm phân tích được giao đánh giá **hồ sơ thiết kế** cho báo cáo chứng từ tháng 11. Họ chưa có tenant hoặc readback thật. Các tên dưới đây là định danh lab:

| Thành phần | Vai trò trong bản thiết kế | Phạm vi được chấp nhận |
|---|---|---|
| CORE_DATA | Space chuẩn bị và bảo vệ giao dịch | Chỉ nhóm kỹ thuật được giao việc; không là audience báo cáo |
| V_SALES_SEC | View giao dịch đã có bảo vệ theo scope | Là nguồn giao dịch duy nhất trong đường được duyệt |
| CONS_SALES | Space nhận protected view | Nhận sản phẩm đã bảo vệ, không nhận nguồn raw |
| V_CONS_SALES | View tiêu thụ, bảo toàn chi tiết | Giữ khóa, dấu tiền, currency và provenance của C17 |
| AM_SCOPE_CURRENCY | Lớp nhóm cho báo cáo | Nhóm theo system/client/company/currency, không trộn tiền |
| D_SCOPE_SAFE | Entity phụ trợ đã được xét quyền riêng | Chỉ trả các member scope được phép theo hợp đồng lab |

Luồng logic trên giấy là:

`Nguồn tổng hợp C17 → V_SALES_SEC → share CORE_DATA sang CONS_SALES → V_CONS_SALES → AM_SCOPE_CURRENCY → consumer được duyệt`.

```mermaid
flowchart TD
    A["Chốt persona, sản phẩm và route được duyệt"] --> B["Nối technical object và inventory phụ trợ"]
    B --> C["Xác minh identity, cut, policy và definition"]
    C --> D{"Context và coverage đủ bằng chứng?"}
    D -- Chưa --> H["UNKNOWN: giao owner bổ sung đúng phạm vi"]
    D -- Có --> E["Dựng expected độc lập theo persona"]
    E --> F["So detail theo khóa và payload"]
    F --> G["So summary theo scope currency và SourceRows"]
    G --> I["Kiểm member phụ trợ theo hợp đồng riêng"]
    I --> J{"Mọi cổng dữ liệu cùng đạt?"}
    J -- Không --> K["HOLD: giữ sai khác tối thiểu được phép"]
    J -- Có --> L["PASS riêng fixture và phạm vi đã kiểm"]
    H --> M["Giữ cổng runtime và phát hành tới khi đủ bằng chứng"]
    K --> M
    L --> M
```

`D_SCOPE_SAFE` đi kèm để giải nghĩa company. Nó có hợp đồng riêng; việc fact được bảo vệ không tự chứng minh mọi tên thành viên hay value help cũng phù hợp audience. Nếu một dimension thực tế được chủ dữ liệu xác nhận là công khai, có thể thiết kế chính sách khác. Không đổi chính sách đó ngầm trong lúc kiểm để làm cho kết quả khớp.

Ở sản phẩm này, người có trách nhiệm kiểm hồ sơ có thể thấy toàn bộ fixture tổng hợp để tính expected. Điều đó không có nghĩa persona U-0 sẽ được nhận cùng bảng hoặc bảng tổng QA. Tách **dữ liệu kiểm của assessor** khỏi **payload cho consumer** ngay cả khi cả hai chỉ là mô hình trong bộ nhớ.

### 2.2 Manifest tối thiểu

| Trường | Giá trị lab | Lý do cần có |
|---|---|---|
| Contract | SHARE06_V1 | Khóa các giả định và cấu trúc kết quả |
| Data cut | C17 | Không so nguồn mới với output cũ |
| Kỳ | 2026-11 | Phạm vi nghiệp vụ, không phải kỳ cấp quyền |
| Source system/client | Có trong từng dòng | Company A không đủ định danh toàn cục |
| Policy | P1; P2 cho ca thu hồi riêng | Không dùng lịch sử quyền cũ cho kết luận hiện tại |
| Definition | DEF7 | Nối với view/mapping đã được duyệt |
| Audience | Persona tổng hợp đã chốt | Không chọn expected từ dữ liệu actual |
| Surface | DETAIL hoặc SUMMARY | Xác định grain và cấu trúc phải kiểm |
| Route | R_SHARED, R_CONSUMER hoặc R_MODEL | Đường được duyệt, không chỉ tên business |
| Coverage | COMPLETE trong mô hình | Không chấp nhận trang đầu như toàn bộ |
| Identity proof | LAB_IDENTITY_REVIEWED | Hằng lab; chưa phải xác thực tenant |

Các chuỗi trên là nhãn quản trị của bài, không phải field hệ thống SAP được bảo đảm tồn tại. Trong triển khai thật, bằng chứng có thể nằm ở nhiều màn hình hoặc hồ sơ; cần nối chúng với cùng lần quan sát. Ghi UNKNOWN nếu chưa có, không phát minh native run ID hay tự đặt một cờ true để thay chứng cứ.

SAP tách việc lưu định nghĩa design-time với triển khai runtime. Một thay đổi đã Save không tự chứng minh consumer đang đọc phiên bản đó. Hồ sơ SHARE-06 yêu cầu liên kết bản thiết kế duyệt với bản runtime được phép dùng; bài chỉ kiểm DEF7 như hằng lab, không tuyên bố đã triển khai. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

### 2.3 Giữ namespace trong tiêu chí company

Scope lab là bộ ba `(system, client, company)`. Khóa dòng là bộ bảy `(system, client, company, fiscalYear, document, item, ledger)`. Tất cả mã là chuỗi; document và item giữ số 0 đầu. Không dùng mô tả công ty hoặc tên người làm khóa.

Một grant cho S1/100/A không cho phép S2/100/A hay S1/200/A. Tiêu chí thực tế phải theo domain và hợp đồng nguồn đã duyệt; không suy từ bài rằng mọi SAP source đều cần đúng ba cột này. Nếu cột company trong sản phẩm đã được canonical hóa, phải giữ mapping có phiên bản và phép chứng minh namespace không bị gộp sai trước khi áp tiêu chí.

## 3. Fixture độc lập: biết trước ai được thấy chứng từ nào

### 3.1 Dữ liệu giao dịch C17

Mọi dòng ở ledger 0L, fiscalYear 2026, postingDate 2026-11-30 và account 400000. Amount là **signed minor units**: VND trong fixture có scale 0, USD scale 2. R04=12345 nghĩa là 123,45 USD. Không có quy đổi tỷ giá. Nhãn Rxx chỉ để giải thích, không thuộc khóa nghiệp vụ.

| Nhãn | System | Client | Company | Document | Item | Currency | SignedMinor |
|---|---|---|---|---|---|---|---:|
| R01 | S1 | 100 | A | 00061001 | 010 | VND | 1200000 |
| R02 | S1 | 100 | A | 00061002 | 010 | VND | -1200000 |
| R03 | S1 | 100 | A | 00061003 | 010 | VND | 0 |
| R04 | S1 | 100 | A | 00061004 | 010 | USD | 12345 |
| R05 | S1 | 100 | A | 00061005 | 010 | USD | -345 |
| R06 | S1 | 100 | B | 00062001 | 010 | VND | 750000 |
| R07 | S1 | 100 | B | 00062002 | 010 | VND | 450000 |
| R08 | S1 | 100 | B | 00062003 | 010 | USD | 2500 |
| R09 | S2 | 100 | A | 00061001 | 010 | VND | 900000 |
| R10 | S1 | 200 | A | 00061001 | 010 | VND | 300000 |
| R11 | S1 | 100 | C | 00063001 | 010 | VND | 500000 |
| R12 | S1 | 100 | C | 00063002 | 010 | VND | -500000 |

R01/R02 bù trừ về tiền nhưng vẫn là hai chứng từ riêng. R03 bằng 0 vẫn có danh tính. R11/R12 cũng bù trừ; nếu bị đưa sai vào kết quả U-A thì tổng tiền U-A không đổi, nhưng phạm vi quyền đã sai. R09/R10 được thiết kế để phát hiện kiểm company mà bỏ namespace.

### 3.2 Allowlist P1 và kỳ vọng theo persona

Bảng sau là **hợp đồng được chủ dữ liệu giả định phê duyệt**, không phải bảng quyền lấy từ SAP. Một persona có nhiều scope được biểu diễn bằng nhiều grant duy nhất; ở đây không dùng wildcard, range hoặc hierarchy grant.

| Persona lab | Các scope được phép ở P1 | Nhãn dòng expected |
|---|---|---|
| U-A | S1/100/A | R01, R02, R03, R04, R05 |
| U-B | S1/100/B | R06, R07, R08 |
| U-AB | S1/100/A và S1/100/B | R01 đến R08 |
| U-C | S1/100/C | R11, R12 |
| U-S2 | S2/100/A | R09 |
| U-200 | S1/200/A | R10 |
| U-0 | Không có grant dữ liệu | Không có payload nghiệp vụ |

Grant chỉ liệt kê scope; nó không tự tạo quyền mở object hoặc quyền export. P1 có bảy grant: một cho U-A, một cho U-B, hai cho U-AB và một cho mỗi U-C/U-S2/U-200. Không có grant U-0. Không dùng role của assessor để bổ sung grant cho persona.

Expected được viết từ hợp đồng và bảng chứng từ **trước** khi chạy mô hình đường đọc. Không lấy output của đường R_SHARED làm chuẩn duy nhất cho R_MODEL, vì cả hai có thể cùng áp nhầm tiêu chí. Oracle ở mục 6 có danh sách dòng chuẩn và danh sách nhãn kỳ vọng riêng với hàm lọc candidate.

### 3.3 Tổng kiểm soát theo scope, không chỉ grand total

| Scope | Số dòng | VND minor | USD minor |
|---|---:|---:|---:|
| S1/100/A | 5 | 0 | 12000 |
| S1/100/B | 3 | 1200000 | 2500 |
| S1/100/C | 2 | 0 | Không có nhóm USD |
| S2/100/A | 1 | 900000 | Không có nhóm USD |
| S1/200/A | 1 | 300000 | Không có nhóm USD |

Tổng kiểm của U-AB là VND1200000 và USD14500, nhưng output SUMMARY còn có **bốn nhóm**, không phải hai: A/VND, A/USD, B/VND, B/USD, cùng system/client. Bỏ company khỏi group key làm thay đổi hợp đồng đầu ra dù hai tổng cuối vẫn đúng.

Chi tiết A/VND có SourceRows=3, positive=1200000, negative=-1200000, zeroRows=1, net=0. C/VND có SourceRows=2, positive=500000, negative=-500000, zeroRows=0, net=0. Hai nhóm net=0 không thể hoán đổi. Với U-0, contract consumer không được nhận nhóm tổng tiền giả lập hoặc khóa chứng từ; việc QA ghi expectedKeys=0 là kết quả assessor, không phải một chỉ tiêu doanh thu được tiết lộ cho U-0.

### 3.4 P2 là một hồ sơ quyền mới

Trong ca thu hồi P2, chủ quyền giả định đã bỏ grant U-A→S1/100/A và bỏ grant U-AB→S1/100/B; các grant còn lại giữ nguyên. Vì vậy:

- U-A không còn payload nghiệp vụ.
- U-AB chỉ còn R01–R05, năm dòng, VND0/USD12000.
- U-B vẫn R06–R08, ba dòng, VND1200000/USD2500.

Kết quả U-B không đổi không chứng minh policy P2 đã có hiệu lực. Một readback mang nhãn P1 vẫn phải giữ UNKNOWN_CONTEXT trong phép đối chiếu yêu cầu P2, kể cả dữ liệu tình cờ giống. Không ghi đè biên bản P1 bằng biên bản P2 và không coi xóa một dòng grant trong giả lập là đã thu hồi quyền thật.

## 4. Thu thập bằng chứng đường chia sẻ mà không nhầm phạm vi

### 4.1 Inventory cạnh và đối tượng phụ trợ

Một người kiểm hồ sơ không bắt đầu bằng yêu cầu mọi quyền. Họ bắt đầu bằng danh sách được owner cho phép kiểm: đối tượng xuất phát, đích nhận, đường consumer, persona, dữ liệu cần thiết và mục đích. Phần không thuộc quyền quan sát được nhờ chủ có thẩm quyền cung cấp bằng chứng hoặc ghi chưa xác minh.

| Cạnh/bề mặt | Điều phải nối được | Điều cần giữ HOLD nếu chưa rõ |
|---|---|---|
| V_SALES_SEC ở CORE_DATA → CONS_SALES | Đúng protected technical object, đúng target space và định nghĩa | Chỉ có tên business hoặc biểu tượng Share |
| Shared view → V_CONS_SALES | Downstream dùng đúng nguồn được duyệt; không thay nguồn giữa kiểm | Không có dependency hoặc mapping phiên bản |
| V_CONS_SALES → nhóm báo cáo | Grain, payload và tổng theo persona giữ đúng | Có tổng nhưng không có khóa nhóm/SourceRows |
| D_SCOPE_SAFE → label/value help | Member scope được phép theo chính sách phụ trợ riêng | Dimension có dữ liệu nhạy cảm chưa được phân loại |
| Consumer → bản trình bày/ảnh lưu | Identity, cut/policy, filter hiệu lực và audience của bằng chứng | Chỉ có ảnh của assessor hoặc snapshot không rõ thời điểm |

Dependency Analysis của công cụ Impact and Lineage có thể bổ sung các quan hệ association và DAC, còn quyền thiếu có thể làm một số object không hiển thị đầy đủ. Vì thế sơ đồ là bằng chứng cấu trúc trong phạm vi nhìn thấy, không phải phép chứng minh tập dòng cuối. Không cố mở object chưa được phép; ghi ranh giới quan sát. [SAP: Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md)

### 4.2 Danh tính tại điểm thực thi

Hồ sơ cần phân biệt:

1. Người đăng nhập ứng dụng.
2. Danh tính được đường kết nối dùng để đọc dữ liệu.
3. Persona mà expected được thiết kế cho.
4. Người được phép xem biên bản hay tệp bằng chứng.

Đây là bốn vai trò khái niệm, không mặc định bốn tài khoản khác nhau. Nếu không có bằng chứng liên kết chúng, chưa kết luận bảo vệ theo end user đã được kiểm. Một nhãn U-A trên dashboard không xác thực identity. Trong oracle, `LAB_IDENTITY_REVIEWED` chỉ đánh dấu giả định đầu vào được cố định; nó không gọi identity provider.

Không sử dụng tài khoản quyền rộng làm đại diện cho U-A. Không đổi quyền hoặc thay connection để vượt qua một request lỗi. Nếu quy trình thật chưa cho phép thử bằng persona cụ thể, giữ phép tính expected và danh sách bằng chứng cần bổ sung, không tự thử đăng nhập.

### 4.3 Giới hạn preview qua ranh giới space

SAP ghi rõ giới hạn của **View as User**: công cụ chỉ mô phỏng DAC phù hợp trong current space và trạng thái triển khai được hỗ trợ; không hỗ trợ trên view được share từ space khác, còn nguồn shared từ space khác có cảnh báo về tính tương đương. Data Viewer cũng có giới hạn lượng dòng hiển thị. Do đó, ảnh preview không thay thế phép đọc consumer được cho phép và bằng chứng coverage đúng đường. Bài không sử dụng chức năng này trên người thật. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

### 4.4 Không giả định dữ liệu đã lọc được đóng băng thành quyền

Một bản chụp đã lọc cho U-A không mặc nhiên là cơ chế đánh giá quyền động cho mọi người. Cần biết ai tạo ảnh, ảnh chứa phạm vi nào, policy ở mốc nào và nơi lưu/nhận cho phép ai xem. Thu hồi P2 phải được kiểm lại trên đường hiện tại; bài không hứa rằng các bản đã phát tán sẽ tự biến mất.

Persistence có điều kiện riêng với DAC: SAP phân biệt view có DAC trực tiếp với view tiêu thụ nguồn đã có DAC và mô tả tác động lên persistence khi thay DAC. Không sửa thiết kế bảo vệ để dễ persist hơn; nếu cần tối ưu, chủ dữ liệu và vận hành đánh giá phương án cùng kiểm chứng lại phạm vi quyền. [SAP: Persisted Views and Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-data-access-control-7a4a983.md)

### 4.5 Trường hợp chia sẻ analytic model riêng

Không lấy quy tắc của view rồi gán cho mọi model. Tài liệu SAP về shared analytic model nêu cách tái sử dụng nó làm nguồn của model khác ở space nhận; việc tiêu thụ SAC có ranh giới object/space cụ thể. Nếu có conversion measure, phải kiểm nguồn bảng/view quy đổi ở space tiêu thụ. Tình huống chính SHARE-06 không có conversion và không triển khai nhánh shared-model này; đây là cổng yêu cầu xem đúng tài liệu nếu chọn đường khác. [SAP: Sharing Analytic Models to Other Spaces](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/sharing-analytic-models-to-other-spaces-8b84bd8.md)

## 5. Ma trận phép thử: phạm vi đúng phải đúng ở nhiều lớp

### 5.1 Bộ ca dương và kết luận riêng

| Ca | Persona/policy | Đầu ra đúng | Kết luận chỉ cho fixture |
|---|---|---|---|
| A | U-A/P1 | 5 dòng; 2 nhóm; VND0/USD12000; member A | PASS bảo toàn tập được phép |
| B | U-B/P1 | 3 dòng; 2 nhóm; VND1200000/USD2500; member B | PASS phạm vi B |
| C | U-AB/P1 | 8 dòng; 4 nhóm; VND1200000/USD14500; member A/B | PASS phạm vi hợp được cấp |
| D | U-C/P1 | 2 dòng; 1 nhóm; VND0, giữ cả hai chứng từ | PASS không đồng nghĩa không có dữ liệu |
| E | U-0/P1 | Không payload detail/summary/member | Đạt contract không tiết lộ của lab |
| F | U-S2/P1 và U-200/P1 | Mỗi persona đúng một dòng namespace riêng | PASS phân biệt company trùng mã |
| G | U-A/P2 và U-AB/P2 | Lần lượt không payload và 5 dòng A | PASS giả lập thu hồi theo policy mới |
| H | U-B/P2 | Dữ liệu không đổi nhưng manifest phải P2 | PASS context và dữ liệu riêng |

Không cộng các ca A–H thành một population; mỗi ca là một lần đánh giá độc lập. Không cộng VND và USD. Không cộng kết quả của U-A và U-AB như hai tập không giao nhau.

### 5.2 Các ca âm có giá trị chẩn đoán

| Sai lệch tổng hợp | Vì sao count hoặc tổng có thể gây nhầm | Cổng bắt buộc phát hiện |
|---|---|---|
| Thêm R11/R12 vào U-A | Hai dòng C cộng ròng 0 | Extra keys và outside scope, không chỉ tổng |
| Bỏ R03 | Net và mọi amount khác vẫn đúng | Thiếu khóa dòng 0 |
| Lặp R03 | Net không đổi | Multiplicity/duplicate key |
| Đổi document R03 sang mã khác | Count và tiền không đổi | Missing/extra key hai phía |
| R01 tăng 100, R02 giảm 100 | Count, key và tổng không đổi | Hai payload amount khác expected |
| U-A nhận thêm R09 hoặc R10 | Company vẫn là A | Scope đủ system/client/company |
| U-AB chỉ nhóm currency | Grand total đúng | Group key, số nhóm và SourceRows theo scope |
| Fact đúng nhưng member list thêm C | Fact total không thay đổi | Entity phụ trợ theo chính sách riêng |
| Envelope dùng identity khác | Dữ liệu có thể giống ở một phạm vi nhỏ | Context/identity gate trước so dữ liệu |
| P2 yêu cầu nhưng readback mang P1 | U-B tình cờ có cùng ba dòng | Policy-version gate |
| Không biết coverage hoặc route | Một vài dòng đúng không chứng minh tập đủ | UNKNOWN_CONTEXT, không gán PASS |
| Amount NULL bị xem như 0 | Dòng 0 có thể che giá trị chưa biết | Cổng schema/amount trước tổng |

Các ca sai chỉ tạo trên mảng tổng hợp trong bộ nhớ, không là chỉ dẫn sửa một đường chạy thật. Khi có dấu hiệu vượt phạm vi trong kiểm thử được phép, hạn chế thu thập/lan truyền payload, giữ bằng chứng tối thiểu theo quy trình sự cố và báo chủ chịu trách nhiệm; không tiếp tục mở rộng phạm vi để xem còn gì.

## 6. Oracle chỉ trong bộ nhớ

Đọc bảng expected trước khi chạy mã. Kết quả mong đợi không được sinh bằng chính hàm `readCandidate`. Các mảng `reference` và `expectedIds` được nhập độc lập; danh sách grant chỉ phục vụ candidate. `routeAssets` là inventory cho bài kiểm, không phải thao tác chia sẻ hay cách cấu hình SAP.

Phép kiểm dùng số nguyên an toàn cho từng amount, sau đó dùng BigInt khi cộng và trả tổng thành chuỗi. Mọi namespace và khóa đều giữ nguyên dạng chuỗi. Hàm `assess` có hai cổng: context không hợp lệ trả UNKNOWN_CONTEXT, còn dữ liệu sai trong context đúng trả HOLD_DATA. PASS_FIXTURE không phải PASS runtime.

```javascript
'use strict';
const assert = (condition, label) => { if (!condition) throw Error(label); };
const clone = x => structuredClone(x);
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const text = x => typeof x === 'string' && x.length > 0;
const keyFields = ['system','client','company','year','document','item','ledger'];
const scope = r => JSON.stringify([r.system,r.client,r.company]);
const key = r => JSON.stringify(keyFields.map(f => r[f]));
const payload = r => JSON.stringify([r.postingDate,r.account,r.currency,r.net]);
const sig = xs => xs.slice().sort();
const mk = (id,system,client,company,document,currency,net) => ({
  id,system,client,company,year:'2026',document,item:'010',ledger:'0L',
  postingDate:'2026-11-30',account:'400000',currency,net
});
const raw = [
  mk('R01','S1','100','A','00061001','VND',1200000),
  mk('R02','S1','100','A','00061002','VND',-1200000),
  mk('R03','S1','100','A','00061003','VND',0),
  mk('R04','S1','100','A','00061004','USD',12345),
  mk('R05','S1','100','A','00061005','USD',-345),
  mk('R06','S1','100','B','00062001','VND',750000),
  mk('R07','S1','100','B','00062002','VND',450000),
  mk('R08','S1','100','B','00062003','USD',2500),
  mk('R09','S2','100','A','00061001','VND',900000),
  mk('R10','S1','200','A','00061001','VND',300000),
  mk('R11','S1','100','C','00063001','VND',500000),
  mk('R12','S1','100','C','00063002','VND',-500000)
];
// Reference is typed independently; no readCandidate, grant or actual output here.
const reference = [
  mk('R01','S1','100','A','00061001','VND',1200000),
  mk('R02','S1','100','A','00061002','VND',-1200000),
  mk('R03','S1','100','A','00061003','VND',0),
  mk('R04','S1','100','A','00061004','USD',12345),
  mk('R05','S1','100','A','00061005','USD',-345),
  mk('R06','S1','100','B','00062001','VND',750000),
  mk('R07','S1','100','B','00062002','VND',450000),
  mk('R08','S1','100','B','00062003','USD',2500),
  mk('R09','S2','100','A','00061001','VND',900000),
  mk('R10','S1','200','A','00061001','VND',300000),
  mk('R11','S1','100','C','00063001','VND',500000),
  mk('R12','S1','100','C','00063002','VND',-500000)
];
const expectedIds = {
  P1: {
    'U-A':['R01','R02','R03','R04','R05'], 'U-B':['R06','R07','R08'],
    'U-AB':['R01','R02','R03','R04','R05','R06','R07','R08'],
    'U-C':['R11','R12'], 'U-S2':['R09'], 'U-200':['R10'], 'U-0':[]
  },
  P2: {
    'U-A':[], 'U-B':['R06','R07','R08'],
    'U-AB':['R01','R02','R03','R04','R05'],
    'U-C':['R11','R12'], 'U-S2':['R09'], 'U-200':['R10'], 'U-0':[]
  }
};
const expectedRows = (u,p) => {
  assert(Object.hasOwn(expectedIds,p) && Object.hasOwn(expectedIds[p],u),'EXPECTED_CONTEXT');
  const ids = expectedIds[p][u];
  return clone(reference.filter(r => ids.includes(r.id)));
};
const grant = (user,system,client,company) => ({user,system,client,company});
const grants1 = [
  grant('U-A','S1','100','A'), grant('U-B','S1','100','B'),
  grant('U-AB','S1','100','A'), grant('U-AB','S1','100','B'),
  grant('U-C','S1','100','C'), grant('U-S2','S2','100','A'),
  grant('U-200','S1','200','A')
];
// Seven records: U-AB has two, five other granted personas have one each.
const grants2 = grants1.filter(g =>
  !(g.user === 'U-A' || (g.user === 'U-AB' && g.company === 'B')));
const grants = {P1:grants1,P2:grants2};
function validateRows(rows) {
  assert(Array.isArray(rows),'ROWS_ARRAY');
  for (const r of rows) {
    assert(keyFields.every(f => text(r[f])),'INVALID_KEY');
    assert(text(r.postingDate) && text(r.account),'INVALID_PAYLOAD');
    assert(['VND','USD'].includes(r.currency),'INVALID_CURRENCY');
    assert(Number.isSafeInteger(r.net),'INVALID_AMOUNT');
  }
}
function validateGrants(gs) {
  const seen = new Set();
  for (const g of gs) {
    assert([g.user,g.system,g.client,g.company].every(text),'INVALID_GRANT');
    const k = JSON.stringify([g.user,g.system,g.client,g.company]);
    assert(!seen.has(k),'DUPLICATE_GRANT'); seen.add(k);
  }
}
function readCandidate(u,p) {
  validateRows(raw); validateGrants(grants[p]);
  const allowed = new Set(grants[p].filter(g => g.user === u).map(scope));
  return clone(raw.filter(r => allowed.has(scope(r))));
}
function totals(rows) {
  validateRows(rows);
  const result = {};
  for (const r of rows) result[r.currency] = (result[r.currency] ?? 0n) + BigInt(r.net);
  return Object.fromEntries(Object.keys(result).sort().map(c => [c,String(result[c])]));
}
function groupRows(rows) {
  validateRows(rows);
  const groups = new Map();
  for (const r of rows) {
    const groupKey = JSON.stringify([r.system,r.client,r.company,r.currency]);
    const g = groups.get(groupKey) ?? {groupKey,rows:0,net:0n,positive:0n,negative:0n,zero:0};
    g.rows++; g.net += BigInt(r.net);
    if (r.net > 0) g.positive += BigInt(r.net);
    if (r.net < 0) g.negative += BigInt(r.net);
    if (r.net === 0) g.zero++;
    groups.set(groupKey,g);
  }
  return [...groups.values()].map(g => ({...g,net:String(g.net),
    positive:String(g.positive),negative:String(g.negative)}))
    .sort((a,b) => a.groupKey.localeCompare(b.groupKey));
}
function compareRows(actual,expected) {
  validateRows(actual); validateRows(expected);
  const collect = rows => {
    const map = new Map();
    for (const r of rows) { const k=key(r); const bucket=map.get(k)??[]; bucket.push(r); map.set(k,bucket); }
    return map;
  };
  const a=collect(actual), e=collect(expected);
  assert([...e.values()].every(v => v.length === 1),'EXPECTED_DUPLICATE');
  const missing=[...e.keys()].filter(k => !a.has(k));
  const extra=[...a.keys()].filter(k => !e.has(k));
  const copies=[...a.values()].reduce((n,rs) => n+Math.max(0,rs.length-1),0);
  const changed=[...e.keys()].filter(k => a.get(k)?.length === 1 && payload(a.get(k)[0]) !== payload(e.get(k)[0]));
  return {missing:missing.length,extra:extra.length,copies,changed:changed.length,
    pass:missing.length===0 && extra.length===0 && copies===0 && changed.length===0};
}
const routeAssets = {
  R_SHARED:['V_SALES_SEC','D_SCOPE_SAFE'],
  R_CONSUMER:['V_SALES_SEC','V_CONS_SALES','D_SCOPE_SAFE'],
  R_MODEL:['V_SALES_SEC','V_CONS_SALES','AM_SCOPE_CURRENCY','D_SCOPE_SAFE']
};
function envelope(u,p,route='R_SHARED') {
  const detail=readCandidate(u,p);
  return {
    contract:'SHARE06_V1',dataCut:'C17',period:'2026-11',policy:p,definition:'DEF7',
    user:u,effectiveUser:u,identityEvidence:'LAB_IDENTITY_REVIEWED',
    route,assets:clone(routeAssets[route]),coverage:'COMPLETE',readState:'COMPLETE',
    detail,summary:groupRows(detail),members:sig([...new Set(detail.map(scope))]),
    runtime:'NOT_EXECUTED'
  };
}
function assess(actual,u,p,route='R_SHARED') {
  const context = actual && actual.contract==='SHARE06_V1' && actual.dataCut==='C17'
    && actual.period==='2026-11' && actual.policy===p && actual.definition==='DEF7'
    && actual.user===u && actual.effectiveUser===u
    && actual.identityEvidence==='LAB_IDENTITY_REVIEWED'
    && actual.route===route && Object.hasOwn(routeAssets,route)
    && same(sig(actual.assets??[]),sig(routeAssets[route]))
    && actual.coverage==='COMPLETE' && actual.readState==='COMPLETE';
  if (!context) return {status:'UNKNOWN_CONTEXT'};
  try {
    const expected=expectedRows(u,p);
    const d=compareRows(actual.detail,expected);
    const groupsOk=same(actual.summary,groupRows(expected));
    const membersOk=same(actual.members,sig([...new Set(expected.map(scope))]));
    return {status:d.pass && groupsOk && membersOk?'PASS_FIXTURE':'HOLD_DATA',
      detail:d,groupsOk,membersOk};
  } catch (error) { return {status:'HOLD_DATA',invalid:error.message}; }
}
const pass = x => x.status==='PASS_FIXTURE';
const hold = x => x.status==='HOLD_DATA';
const unknown = x => x.status==='UNKNOWN_CONTEXT';
const expectedTotals = {
  'U-A':{USD:'12000',VND:'0'},'U-B':{USD:'2500',VND:'1200000'},
  'U-AB':{USD:'14500',VND:'1200000'},'U-C':{VND:'0'},
  'U-S2':{VND:'900000'},'U-200':{VND:'300000'},'U-0':{}
};
assert(raw.length===12 && new Set(raw.map(key)).size===12,'BASELINE_KEYS');
assert(compareRows(raw,reference).pass,'BASELINE_REFERENCE');
assert(grants1.length===7 && grants2.length===5,'GRANT_COUNTS');
for (const [u,expected] of Object.entries(expectedTotals)) {
  assert(same(totals(expectedRows(u,'P1')),expected),'INDEPENDENT_TOTAL_'+u);
  for (const route of Object.keys(routeAssets)) {
    assert(pass(assess(envelope(u,'P1',route),u,'P1',route)),'POSITIVE_'+u+'_'+route);
  }
}
for (const u of Object.keys(expectedIds.P2)) {
  assert(pass(assess(envelope(u,'P2'),u,'P2')),'P2_'+u);
}
assert(envelope('U-0','P1').detail.length===0 && envelope('U-0','P1').summary.length===0,'NO_ENTITLEMENT');
assert(envelope('U-A','P1').summary.length===2,'A_GROUPS');
assert(envelope('U-AB','P1').summary.length===4,'AB_GROUPS');
assert(envelope('U-A','P2').detail.length===0,'REVOKED_A');
assert(envelope('U-AB','P2').detail.length===5,'REVOKED_AB_B');
const report = [];
const negative = (name,mutate,u='U-A',p='P1') => {
  const a=envelope(u,p); mutate(a);
  const r=assess(a,u,p); assert(hold(r)||unknown(r),'NEGATIVE_'+name);
  report.push([name,r.status]); return {a,r};
};
const leak=negative('N1_EXTRA_ZERO_NET_SCOPE',a => {
  a.detail.push(clone(raw[10]),clone(raw[11])); a.summary=groupRows(a.detail);
  a.members=sig([...new Set(a.detail.map(scope))]);
});
assert(same(totals(leak.a.detail),expectedTotals['U-A']),'LEAK_TOTAL_UNCHANGED');
assert(leak.r.detail.extra===2,'LEAK_KEYS');
negative('N2_MISSING_ZERO',a => {a.detail=a.detail.filter(r => r.id!=='R03');a.summary=groupRows(a.detail);});
negative('N3_DUPLICATE_ZERO',a => {a.detail.push(clone(raw[2]));a.summary=groupRows(a.detail);});
const wrongKey=negative('N4_WRONG_ZERO_KEY',a => {a.detail.find(r=>r.id==='R03').document='00999999';});
assert(wrongKey.r.detail.missing===1 && wrongKey.r.detail.extra===1,'WRONG_KEY_COUNTS');
const compensated=negative('N5_COMPENSATED_PAYLOAD',a => {
  a.detail.find(r=>r.id==='R01').net+=100; a.detail.find(r=>r.id==='R02').net-=100;
  a.summary=groupRows(a.detail);
});
assert(compensated.r.detail.changed===2 && same(totals(compensated.a.detail),expectedTotals['U-A']),'COMPENSATED');
negative('N6_OTHER_SYSTEM',a => {a.detail.push(clone(raw[8]));a.summary=groupRows(a.detail);});
negative('N7_OTHER_CLIENT',a => {a.detail.push(clone(raw[9]));a.summary=groupRows(a.detail);});
negative('N8_SUMMARY_SCOPE_COLLAPSE',a => {a.summary=a.summary.map(g=>({...g,groupKey:'currency-only'}));},'U-AB');
negative('N9_SIDE_MEMBER',a => {a.members.push(JSON.stringify(['S1','100','C']));});
negative('N10_IDENTITY_MISMATCH',a => {a.effectiveUser='LAB_ASSESSOR';});
negative('N11_INCOMPLETE',a => {a.coverage='FIRST_PAGE_ONLY';});
negative('N12_WRONG_ASSET_INVENTORY',a => {a.assets.push('UNAPPROVED_ENTITY');});
negative('N13_NULL_AMOUNT',a => {a.detail[0].net=null;});
negative('N14_NULL_KEY',a => {a.detail[0].company=null;});
negative('N15_NO_GRANT_PAYLOAD',a => {a.summary=[{groupKey:'ALL',net:'0'}];},'U-0');
negative('N16_READ_ERROR',a => {a.readState='FAILED';});
negative('N17_WRONG_DEFINITION',a => {a.definition='DEF6';});
negative('N18_WRONG_CUT',a => {a.dataCut='C16';});
const stale=envelope('U-B','P1');
assert(unknown(assess(stale,'U-B','P2')),'STALE_POLICY_EVEN_EQUAL_DATA');
const commonMode=envelope('U-A','P1');
commonMode.detail.push(clone(raw[10]),clone(raw[11]));
commonMode.summary=groupRows(commonMode.detail);
commonMode.members=sig([...new Set(commonMode.detail.map(scope))]);
assert(same(commonMode,clone(commonMode)) && hold(assess(commonMode,'U-A','P1')),'COMMON_MODE_NOT_ORACLE');
const reorder=envelope('U-A','P1'); reorder.detail.reverse();
assert(pass(assess(reorder,'U-A','P1')),'ROW_ORDER_NOT_IDENTITY');
let duplicateGrantCaught=false;
try {validateGrants([...grants1,clone(grants1[0])]);} catch {duplicateGrantCaught=true;}
assert(duplicateGrantCaught,'DUPLICATE_GRANT_REJECTED');
console.log('P1 positive checks: 7 personas x 3 route manifests');
console.log('P2 positive checks: 7 personas; grant records P1=7/P2=5');
console.log('U-A P1 rows=5 groups=2 VND=0 USD=12000 minor');
console.log('U-AB P1 rows=8 groups=4 VND=1200000 USD=14500 minor');
console.log('N1 extraKeys=2 while both currency totals remain unchanged');
console.log('N4 missing=1 extra=1; N5 changed=2');
console.log('negative cases',report.length,'plus stale policy/common-mode/duplicate grant');
console.log('ALL_SYNTHETIC_SHARING_ASSERTIONS_PASSED');
```

### 6.1 Cách đọc kết quả và giới hạn của mô hình

Bảng P1 ở mục 3.2 có **bảy** record grant: U-AB có hai và năm persona có grant còn lại có một. U-0 không có record. P2 còn năm record sau hai thu hồi. Số record quyền không là số người, số dòng fact hoặc số nhóm tiền. Cần tự đếm các grain này trước khi diễn giải log.

Kết quả quan trọng là N1: U-A có thêm hai khóa ngoài phạm vi dù VND0/USD12000 vẫn không đổi. Hàm so sánh nhận diện hai extra key; việc một nguồn và một consumer cùng trả sai tập đó không trở thành PASS chỉ vì chúng đồng ý. N5 cho thấy riêng cổng scope cũng chưa đủ: hai amount trong phạm vi bị sửa bù nhau nhưng vẫn phải HOLD_DATA.

`members` trong oracle cố ý là danh sách scope có dòng expected, để bộ kiểm nhỏ và đóng. Đây **không** phải định nghĩa tổng quát cho value help thật: một thành viên được cấp quyền có thể chưa có fact trong kỳ mà vẫn được phép hiển thị theo hợp đồng riêng. Khi thay yêu cầu, cần expected member độc lập từ permission/master manifest, không suy tự động từ fact hoặc chỉ sao chép hàm này.

Mô hình chưa kiểm identity provider, grant cache, quyền object thực, dependency runtime, SAC, export, kích thước dữ liệu, concurrency hoặc tình huống source đổi khi query đang chạy. Các route manifest chỉ là điều kiện đầu vào được giả định, không thực thi chuỗi Datasphere. Không thể lấy thông báo ALL_SYNTHETIC... để xác nhận đã giữ quyền qua một đường chia sẻ thật.

## 7. Sản phẩm mẫu: từ phát hiện hai dòng C đến quyết định

### 7.1 Câu chuyện đầu-cuối

Chủ sản phẩm muốn CONS_SALES dùng C17 theo P1, với ba route đã được duyệt về mặt thiết kế. U-A có hai dòng VND bù trừ, một dòng 0 và hai dòng USD. Nhóm kiểm tự tính expected năm khóa, hai nhóm, VND0/USD12000; lập inventory chỉ gồm protected view và entity phụ trợ được phê duyệt.

Trong **ca giả lập N1**, candidate có thêm R11/R12 của company C. Người kiểm không tiếp tục tìm thêm dữ liệu ngoài phạm vi và không lưu một bản export rộng. Họ ghi mã ca, hai khóa tổng hợp, scope sai, chênh lệch count cùng kết luận HOLD_DATA. Biên bản không được ghi “DAC của SAP lỗi”, vì mô hình chưa cho biết nguyên nhân ở mapping, inventory, identity hay lớp consumer thật. Với dữ kiện hiện có chỉ khẳng định candidate không đúng hợp đồng.

Sau khi candidate tổng hợp được thay bằng A, oracle PASS cho P1. Nhóm vẫn giữ cổng runtime UNKNOWN và release HOLD, vì chưa có quan sát tenant được phép. Khi P2 thu hồi xuất hiện trong tình huống, tạo hồ sơ mới và expected mới; không dùng PASS P1 cho thời điểm P2.

### 7.2 Những quyết định thiết kế có lý do

| Quyết định của hồ sơ | Vì sao chọn | Phản ví dụ mà nó ngăn |
|---|---|---|
| Expected theo từng persona, đủ namespace | Cùng mã A tồn tại ở nhiều miền định danh | Nhận thêm R09 hoặc R10 mà vẫn nghĩ là đúng company |
| So tập khóa và payload trước grand total | Dòng ngoài phạm vi hoặc sai payload có thể bù nhau | N1 và N5 giữ nguyên tổng tiền |
| Kiểm inventory và entity phụ trợ riêng | Bảo vệ một fact không mô tả toàn bộ bề mặt công bố | Member C xuất hiện dù fact U-A đúng |
| Tách data cut, policy và definition | Mỗi loại thay đổi có vòng đời khác nhau | U-B vẫn đúng tiền nhưng đang dùng nhãn P1 khi phải kiểm P2 |
| Giữ PASS fixture khác release | Bài không quan sát được hạ tầng thật | Biến oracle cục bộ thành chứng nhận quyền tenant |

**Ngoại lệ:** Nếu không có bằng chứng identity hoặc một phần dependency bị che vì thiếu quyền, giữ UNKNOWN_CONTEXT và giao owner bổ sung đúng phần cần thiết. Không ghi thiếu bằng chứng thành “không có rủi ro”. Nếu request trả lỗi, không coi mảng rỗng của phần hiển thị là dữ liệu hoàn tất. Nếu có thay đổi scope, policy hoặc đối tượng tiêu thụ, lập lại expected và kiểm lại cả tập được phép lẫn tập bị chặn.

### 7.3 Biên bản có thể tự đối chiếu

```text
Artifact: LAB_SHARE06_N1
Evidence type: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Contract: SHARE06_V1
Cut / period / policy / definition: C17 / 2026-11 / P1 / DEF7
Persona: U-A; effective identity assumed U-A in lab only
Route manifest: R_SHARED; assets V_SALES_SEC + D_SCOPE_SAFE
Expected detail: R01,R02,R03,R04,R05; five unique business keys
Observed candidate: expected five plus R11,R12
Expected / observed currency totals: VND 0/0; USD 12000/12000 minor
Missing / extra keys / duplicate copies / changed unique keys: 0 / 2 / 0 / 0
Finding: candidate contains S1/100/C outside U-A contract
Data decision: HOLD_DATA, even though net totals agree
SAP root cause: NOT DETERMINED
SAP identity / deployment / consumer readback: NOT_EXECUTED
Release decision: HOLD; no real share, export or permissions change performed
Owner action required: review approved route/mapping/identity evidence in scope
Recheck: preserve this finding; new case after authorized correction
```

Biên bản A sau đó có năm dòng, hai nhóm, missing/extra/copies/changed đều 0; PASS_FIXTURE. Nó phải liên kết với N1 để giữ lịch sử phát hiện, không sửa N1 thành PASS. Phần runtime không thay đổi trạng thái chỉ vì mô hình đã tính đúng.

### 7.4 Tiêu chí nghiệm thu cho bộ hồ sơ SHARE06_V1

Chuỗi sản phẩm là hợp đồng và inventory ở mục 2 → expected ở mục 3 → ma trận và oracle ở mục 5–6 → biên bản N1 → biên bản A liên kết → cổng runtime còn mở. Bảng sau khóa kết luận của từng nhánh; không cộng các ca độc lập và không biến bước trên giấy thành thao tác Share thật.

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận bắt buộc |
|---|---|---|
| C17/P1/DEF7, U-A và đúng route manifest | So expected R01–R05, payload, hai nhóm và member A | Năm khóa, VND0/USD12000 minor, mọi sai khác 0; PASS_FIXTURE đúng phạm vi |
| Candidate N1 thêm R11/R12 của C | So tập khóa trước tổng tiền | Extra2 dù VND0/USD12000 không đổi; HOLD_DATA và giữ hai mã khóa tổng hợp trong biên bản |
| Detail U-A đúng nhưng member phụ trợ thêm C | Kiểm hợp đồng entity phụ trợ riêng | Cổng detail có thể đạt; hồ sơ chung vẫn HOLD_DATA, không dùng fact total thay bằng chứng member |
| Yêu cầu P2 nhưng envelope U-B vẫn P1 | Kiểm policy trước phép so dữ liệu | UNKNOWN_CONTEXT dù ba dòng B và tiền không đổi; cần bằng chứng hiệu lực, không sửa nhãn actual |
| U-0/P1 và request COMPLETE trong mô hình | Kiểm cả detail, summary và member | Không payload nghiệp vụ theo contract; summary ALL/net0 vẫn bị chặn, không suy mã HTTP của SAP |
| A/P1 đạt trong bộ nhớ, chưa có readback tenant | Tách kết luận dữ liệu khỏi cổng vận hành | PASS_FIXTURE; runtime NOT_EXECUTED và release HOLD; chủ model/quyền/consumer cung cấp phần bằng chứng còn thiếu |

Nếu identity, dependency hoặc coverage chưa quan sát được đúng quyền, dừng ở nhánh UNKNOWN/HOLD và nêu owner, thay vì chia sẻ rộng để thử. Nếu có dấu hiệu payload vượt scope trong kiểm thử được duyệt, không tiếp tục mở rộng đọc; giữ bằng chứng tối thiểu theo quy trình và phạm vi được phép.

## Lỗi thường gặp và cách sửa

| Cách kết luận sai | Hệ quả | Cách sửa hồ sơ/phép kiểm |
|---|---|---|
| “Có biểu tượng Share và khóa là đủ” | Nhầm thiết kế với readback đúng audience | Nối technical ID, target space, identity và phiên bản cùng observation |
| “U-A tổng 0 nên không có dữ liệu” | Mất R01/R02/R03 và nhầm với không quyền | So năm khóa và SourceRows theo currency; không chỉ nhìn net |
| “Cùng mã company A thì đúng” | Lẫn S2 hoặc client200 | Giữ namespace và ca R09/R10 riêng |
| “Một đường có DAC thì mọi bề mặt đều được bảo vệ” | Bỏ sót dimension/value help hoặc artifact | Có inventory bề mặt và contract audience riêng cho từng phần |
| “Hai client đồng ý thì đã đúng” | Lỗi chung được làm chuẩn cho nhau | Dùng expected độc lập và ca N1 common-mode |
| “Preview của modeler đại diện end user” | Phép kiểm sai ranh giới danh tính | Ghi giới hạn preview/shared source; chờ readback được phép trên đúng đường |
| “P2 có cùng tiền U-B nên policy mới chắc đã tới” | Không phát hiện bằng chứng quyền cũ | Chặn sai policy version trước so dữ liệu |
| “Lỗi đọc trả bảng trống là deny tốt” | Che sự cố và không chứng minh enforcement | Tách trạng thái lỗi, empty thành công và no-entitlement theo hợp đồng |
| “Muốn đủ dependency thì chia sẻ tất cả nguồn” | Mở rộng disclosure ngoài nhiệm vụ | Chỉ yêu cầu dependency đã được owner xét; không tự chia sẻ raw/quyền |
| “Bỏ cột company khỏi báo cáo là giới hạn quyền” | Dòng và số tổng vẫn có thể vượt phạm vi | Kiểm source scope trước projection, không xem ẩn cột là DAC |
| “Lưu ảnh đã lọc là thay quyền động” | Ảnh cũ có audience/policy không được kiểm | Quản lý artifact, thời hạn và thu hồi riêng; không hứa tự xóa mọi bản sao |
| “PASS oracle có nghĩa đã nghiệm thu SAP” | Tuyên bố vượt bằng chứng | Giữ rõ PASS_FIXTURE, UNKNOWN runtime và HOLD release |

## Bài thực hành

Các bài chỉ dùng fixture và giấy hoặc mã trong bộ nhớ. Không đăng nhập, kết nối, Share, export hay thay đổi bất kỳ quyền thật nào. Tự làm trước khi mở phần đối chiếu.

### Bài 1. Năm, bảy và hai có cùng ý nghĩa không?

**Đầu vào:** P1 và bảng chứng từ. Persona U-A; candidate gồm R01–R05 cùng R11/R12.

**Cần nộp:** Count, số khóa, số dòng ngoài scope, tổng theo currency và số nhóm của expected/candidate. Viết kết luận một câu, nêu cổng nào bắt lỗi dù tổng bằng nhau. Đếm số record grant P1 độc lập và giải thích vì sao không dùng nó thay count fact.

### Bài 2. Dòng 0, nhóm 0 và không quyền

**Đầu vào:** U-A, U-C, U-0 ở P1. Xét thêm candidate U-A bỏ R03, và candidate U-0 chứa một dòng summary ALL/net0.

**Cần nộp:** Với từng persona, ghi số dòng detail/số nhóm và ý nghĩa số 0. Với hai candidate, chỉ rõ thiếu khóa hoặc payload trái contract. Không suy ra giao diện SAP thật phải trả HTTP status hay nhãn giống oracle.

### Bài 3. Thu hồi nhưng tiền không đổi

**Đầu vào:** Hồ sơ yêu cầu P2; người kiểm chỉ có envelope P1 cho U-B, số liệu đúng ba dòng B. Đồng thời có envelope P2 cho U-AB.

**Cần nộp:** Kết luận context cho U-B và expected chi tiết/tổng/nhóm cho U-AB P2. Nêu bằng chứng cần có để xem xét lại U-B, không yêu cầu cấp thêm quyền và không thay nhãn policy trong actual để ép khớp.

### Bài 4. Sai namespace và sai entity phụ trợ

**Đầu vào:** Ca X thêm R09 vào U-A. Ca Y giữ đúng năm fact U-A nhưng danh sách member thêm S1/100/C. Đây là hai ca độc lập.

**Cần nộp:** Với X, count và tổng currency mới cùng scope sai; với Y, giải thích vì sao kiểm fact có thể PASS nhưng hồ sơ đường chia sẻ vẫn HOLD. Đề xuất cổng member theo hợp đồng, đồng thời ghi giới hạn của cách lấy member từ fact trong oracle.

### Bài 5. Cùng grand total, sai grain báo cáo

**Đầu vào:** U-AB P1. Một báo cáo chỉ trả hai nhóm currency, cộng đúng VND1200000/USD14500 và SourceRows VND5/USD3.

**Cần nộp:** Liệt kê bốn group key chuẩn, NetMinor và SourceRows của từng nhóm. Phân biệt một layout currency-only được owner phê duyệt mới với việc dùng layout đó làm actual cho contract SHARE06_V1. Không cộng hai output như hai sản phẩm không giao nhau.

### Bài 6. Soạn kết luận đủ dùng, không vượt bằng chứng

**Đầu vào:** Oracle A/P1 đạt; inventory và identity chỉ là hằng lab. Chưa có runtime version, readback consumer thật hoặc xác nhận audience của artifact. Người nhận muốn ghi “đã bảo đảm phân quyền xuyên space”.

**Cần nộp:** Một biên bản tối đa tám dòng, có phạm vi PASS, giới hạn và owner cần cung cấp bằng chứng. Thêm nhánh nếu quan sát thật được phép sau này cho thấy dòng ngoài phạm vi: giữ bằng chứng tối thiểu, không tiếp tục mở rộng đọc hoặc export dữ liệu.

<details>
<summary>Đối chiếu sáu bài thực hành</summary>

**Bài 1.** Expected U-A có 5 dòng/5 khóa, candidate 7 dòng/7 khóa và 2 extra key R11/R12. Expected có 2 nhóm A/VND và A/USD; candidate có thêm C/VND thành 3 nhóm. Cả hai có VND0/USD12000 minor. HOLD_DATA vì thêm scope C, không phải vì total khác. P1 có 7 record grant; số record quyền là grain user-scope, không phải dòng chứng từ.

**Bài 2.** U-A: 5 dòng, 2 nhóm; VND0 từ ba dòng VND, USD12000 từ hai dòng. U-C: 2 dòng, 1 nhóm VND0 do hai dòng bù trừ. U-0: không có payload detail/summary/member theo contract. Bỏ R03 khiến U-A còn 4 dòng và thiếu một khóa dù hai tổng không đổi. Summary ALL/net0 cho U-0 là payload không được contract cho phép; không thể ký chỉ vì số tiền bằng 0. Đây là chính sách lab, không mô tả mặc định mọi client.

**Bài 3.** U-B P1 đối chiếu yêu cầu P2 trả UNKNOWN_CONTEXT dù các giá trị tình cờ giống. Cần bằng chứng policy hiệu lực tại đúng lần đọc, identity, object/definition và cut liên kết; không sửa nhãn actual. U-AB/P2 chỉ R01–R05, 5 dòng/5 khóa, 2 nhóm: A/VND SourceRows3 net0; A/USD SourceRows2 net12000. Việc bỏ B là thu hồi một scope trong mô hình, không chứng minh đã thu hồi tenant.

**Bài 4.** X có 6 dòng, VND900000/USD12000 minor; extra R09 thuộc S2/100/A, không phải grant S1/100/A. Y giữ 5 fact và totals đúng nhưng member list không theo contract, nên overall HOLD_DATA. Phải có expected member scope riêng cho bề mặt phụ trợ. Oracle dùng member từ expected fact chỉ theo giả định fixture; nếu value help được phép có member chưa phát sinh, cần permission/master manifest riêng.

**Bài 5.** S1/100/A/VND: SourceRows3, net0; A/USD: 2, 12000; B/VND: 2, 1200000; B/USD: 1, 2500. Hai nhóm currency-only có thể là một layout khác hợp lệ sau khi owner chốt hợp đồng mới, nhưng không thỏa group key của SHARE06_V1 trong phép kiểm này. SourceRows currency đúng không chứng minh giữ đúng phân bố company.

**Bài 6.** Có thể ghi: “SHARE06_V1/C17/P1/DEF7; U-A; expected năm khóa, hai nhóm, VND0/USD12000. Data PASS_FIXTURE. Inventory/identity là giả định, SAP runtime NOT_EXECUTED; release HOLD. Chủ mô hình cung cấp định nghĩa runtime và dependency được phép; chủ quyền xác nhận persona/policy; chủ consumer cung cấp readback cùng cut/coverage và audience. Nếu có dòng ngoài scope trong kiểm thử được duyệt, dừng phạm vi đó, giữ chỉ bằng chứng tối thiểu đúng quyền và chuyển owner xử lý; không mở rộng truy vấn hoặc xuất rộng.” Không viết đã bảo đảm phân quyền xuyên space.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở phần gợi ý. Các câu này kiểm cách diễn giải bằng chứng, không yêu cầu thao tác trên SAP.

1. Vì sao quyền thấy một shared object và quyền nhận mọi dòng của object là hai câu hỏi khác nhau?
2. Trong mô hình, ba route manifest đều PASS có chứng minh ba chuỗi thực thi SAP đã giữ cùng identity hay không? Hằng inventory giúp kiểm điều gì?
3. Vì sao request lỗi rồi màn hình trống không thể được dùng thay ca no-entitlement thành công?
4. Nếu một member được cấp quyền nhưng không phát sinh fact trong kỳ, có được mặc định loại member đó khỏi mọi value help không?
5. Một preview View as User trên nguồn shared có đủ thay readback của consumer không? Cần ghi ranh giới nào?
6. Vì sao tối ưu bằng persistence hoặc đổi sang shared analytic model phải được đánh giá lại thay vì chỉ dùng PASS của đường protected view cũ?
7. Policy P2 đã chặn một lần đọc hiện tại thì có thể khẳng định mọi artifact cũ tự mất quyền truy cập không? Phần trách nhiệm nào còn riêng?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

**Câu 1.** Availability cho biết object có được đưa vào phạm vi dùng hay không; row scope cho biết các khóa và giá trị mà persona được nhận. Cần cả quyền dùng object, đúng identity và tiêu chí dòng được duyệt; biểu tượng Share hoặc tên role không thay đối chiếu tập payload.

**Câu 2.** Không. Route và inventory là điều kiện đầu vào cố định của fixture, chỉ giúp phát hiện context/asset list khác hợp đồng. Oracle không chạy ba đường SAP, xác thực identity provider hay kiểm runtime; muốn kết luận enforcement phải có bằng chứng được phép trên từng đường thực dùng.

**Câu 3.** Lỗi không chứng minh truy vấn đã đánh giá quyền và hoàn tất. Trong oracle, readState khác COMPLETE giữ UNKNOWN_CONTEXT; U-0 chỉ được nhận kết luận contract khi request và context hợp lệ đồng thời không có detail/summary/member nghiệp vụ. Không áp nhãn lab thành một mã phản hồi bắt buộc cho mọi client.

**Câu 4.** Không. Quyền thành viên và sự hiện diện giao dịch là hai population có thể khác nhau. SHARE06_V1 giới hạn member theo expected fact chỉ để đóng fixture; hợp đồng value help khác phải có expected độc lập từ permission/master manifest và audience đã duyệt.

**Câu 5.** Không. Tài liệu giới hạn chức năng này theo current space, trạng thái triển khai và trường hợp shared object/source; preview còn có phạm vi hiển thị. Hồ sơ phải ghi đúng object, persona, loại preview, coverage và phần chưa kiểm trên consumer, không dùng ảnh của modeler làm bằng chứng end user.

**Câu 6.** Vị trí DAC ảnh hưởng điều kiện persistence; shared analytic model còn có ranh giới tiêu thụ và nguồn conversion theo space sử dụng. Một phương án mới cần đúng tài liệu, dependency, audience và readback theo hợp đồng; không chuyển bảo vệ hoặc mở thêm nguồn chỉ để làm phương án nhanh hơn.

**Câu 7.** Không. Quyền trên đường đọc động và vòng đời ảnh/tệp đã lưu là hai phạm vi quản trị. Artifact cần audience, nơi lưu, thời hạn, cách thu hồi và bằng chứng xử lý riêng theo chính sách; bài không quan sát hay hứa xóa mọi bản sao.

</details>

## Checklist nghiệm thu

- [ ] Manifest có technical object, route, source/target space, persona và inventory phụ trợ được owner duyệt; không chỉ có business name.
- [ ] Quyền công cụ/object tách khỏi row scope và audience nhận biên bản; không dùng assessor thay consumer.
- [ ] Cut C17, kỳ 2026-11, policy P1/P2 và definition DEF7 được nối với cùng lần đánh giá; phần thiếu ghi UNKNOWN.
- [ ] Scope giữ system/client/company, fact giữ đủ bảy khóa chuỗi và số 0 đầu; không gộp R09/R10 với S1/100/A.
- [ ] Expected nhập độc lập; P1 có bảy grant, P2 có năm grant, không dùng record quyền như count fact hoặc người dùng.
- [ ] U-A/P1 có năm khóa, hai nhóm, VND0/USD12000 minor; R03 bằng 0 và các dòng âm được kiểm hiện diện/payload.
- [ ] So detail hai phía và multiplicity; N1 extra2 và N5 changed2 bị chặn dù tổng tiền vẫn đúng.
- [ ] Summary giữ scope–currency và SourceRows; U-AB/P1 bốn nhóm, không coi hai grand total là output cùng grain.
- [ ] Entity phụ trợ có expected theo chính sách riêng; không suy mọi value help từ fact ngoài giả định đã nêu.
- [ ] No-entitlement không có payload nghiệp vụ theo contract; lỗi đọc, trang đầu hoặc context cũ không bị gắn PASS deny.
- [ ] Preview xuyên space, persistence, shared model, conversion và artifact được đánh giá đúng đường nếu dùng; không dùng PASS fixture thay bằng chứng runtime.
- [ ] Hồ sơ giữ N1/A và P1/P2 riêng, owner/điều kiện kiểm lại; không có dữ liệu thật, bí mật, thay quyền, Share/export/deploy hay tuyên bố đã kiểm tenant.

## Ghi nhớ trước khi ký hồ sơ


- Chốt technical object và route, không chỉ business name.
- Tách quyền công cụ/object với phạm vi dòng và audience nhận bằng chứng.
- Đặt expected theo persona và policy đã duyệt trước khi xem actual.
- Giữ namespace, khóa nguồn, dấu, currency, dòng 0 và payload trong phép đối chiếu.
- Kiểm detail, summary và entity phụ trợ như ba hợp đồng có liên quan, không mặc định một phần đúng kéo theo mọi phần đúng.
- Mọi context thiếu hoặc cũ giữ UNKNOWN/HOLD; request lỗi không được đổi thành dữ liệu rỗng đạt.
- Không dùng preview hạn chế qua space hoặc tài khoản modeler thay consumer readback.
- Nhận diện persistence, shared model, conversion và artifact là các nhánh cần kiểm riêng nếu dùng.
- Giữ hồ sơ theo cut/policy/version và lịch sử phát hiện; không sửa nhãn chuẩn để khớp candidate.
- Kết quả trong bộ nhớ không là quyền thực hiện Share, export, deploy hay thay permission và không xác nhận đã kiểm tenant.

## Tài liệu tham khảo

Các nguồn SAP chính thức được đối chiếu ngày **17/12/2026**. Khả năng hỗ trợ có thể đổi theo release, storage type, loại object và đường consumer. SHARE-06, persona, số liệu, schema oracle, ngưỡng và nhãn quyết định là thiết kế học tập, không phải dữ liệu hay SLA do SAP cung cấp.

1. [Sharing Entities and Task Chains to Other Spaces](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Creating-Finding-Sharing-Objects/sharing-entities-and-task-chains-to-other-spaces-64b318f.md): chia sẻ entity, protected view, supporting entities và phạm vi dependency.
2. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): row-level security, ranh giới space và giới hạn file-space.
3. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): quyền preview, coverage và giới hạn View as User với shared objects.
4. [Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md): dependency analysis, association/DAC và object không được phép xem.
5. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt định nghĩa lưu và runtime.
6. [Persisted Views and Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-data-access-control-7a4a983.md): persistence phụ thuộc vị trí DAC và tác động thay đổi.
7. [Exposing Data For Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/exposing-data-for-consumption-40ec77e.md): đối tượng và loại đường tiêu thụ được hỗ trợ.
8. [Sharing Analytic Models to Other Spaces](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/sharing-analytic-models-to-other-spaces-8b84bd8.md): tái sử dụng shared model và conversion theo space tiêu thụ.
9. [Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md): phân biệt quyền ứng dụng, object và consumption.

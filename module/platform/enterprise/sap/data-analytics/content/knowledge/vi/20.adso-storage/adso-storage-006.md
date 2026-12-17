# Đọc vùng dữ liệu và dấu vết thay đổi được cấu hình

> **Trọng tâm bài học:** Đọc inbound, current state và dấu vết thay đổi theo đúng cấu hình aDSO, grain và điểm cắt để giải thích số liệu báo cáo từ chứng từ. **Nguyên tắc cốt lõi:** Tách khóa nghiệp vụ khỏi tọa độ nhận/activation, so từng payload và đóng góp đúng dấu trước khi dùng số dòng hoặc tổng tiền để kết luận đủ dữ liệu.

## Mục tiêu học tập

- Phân biệt câu hỏi về lần nhận, trạng thái hiện hành và delta cần chuyển tiếp bằng vùng bằng chứng phù hợp.
- Lập hồ sơ object/configuration, scope, cut, cửa sổ log và quyền xem mà không suy mô hình từ tên bảng.
- Tính số dòng inbound/current/ledger cùng tổng riêng VND và USD tại năm stage S0–S4.
- Đối chiếu K, tọa độ kỹ thuật và thuộc tính cũ/mới để phát hiện mất zero, bù trừ tiền hoặc chuyển sai nhóm.
- Phân loại kết luận PASS, FAIL và HOLD khi current đúng nhưng log thiếu, scope khác hoặc FULL chưa đầy đủ.
- Bàn giao hồ sơ kiểm chứng chỉ-đọc, tách bằng chứng fixture khỏi runtime, nguồn và quyền SAP chưa xác minh.

## 1. Đọc đúng vùng trước khi kết luận thiếu hoặc trùng dữ liệu

Trong một mô hình BW/4HANA, cùng một dòng chứng từ có thể được quan sát ở nhiều thời điểm: vừa đến, đã được hợp nhất thành trạng thái hiện hành, hoặc được biểu diễn bằng các ảnh thay đổi để đưa sang đích tiếp theo. Ba lần quan sát đó không nhất thiết có cùng grain, cùng khóa hoặc cùng số dòng. Ghép tất cả vào một bảng rồi cộng tiền thường tạo ra một kết quả có vẻ hợp lý nhưng sai câu hỏi.

Bài này thuộc chương **Lưu dữ liệu bằng aDSO** của module **SAP Data Analytics**. Ta học cách đọc vùng dữ liệu và dấu vết đã được cấu hình, sau đó chứng minh một số báo cáo từ chứng từ tổng hợp. Đầu ra là hồ sơ đối chiếu: đang xem đối tượng nào, cấu hình nào, vùng nào, phạm vi nào, điểm cắt nào, và bằng chứng nào nối được các lớp.

**Ranh giới thực hành:** mọi ID, chứng từ, request, ảnh nguồn và kết quả dưới đây là dữ liệu giả lập. Không có kết nối SAP, truy vấn SQL/ABAP, thao tác nạp, activation, compression, xóa request hay thay cấu hình. Mã JavaScript chỉ biến đổi mảng trong bộ nhớ. Nó không gọi SAP và không chứng nhận runtime, quyền thật, hiệu năng hay tính đầy đủ của một nguồn thật.

SAP cung cấp chức năng hiển thị dữ liệu và change log trong công cụ quản trị BW/4HANA; mô hình hóa và theo dõi luồng nạp có vai trò công cụ khác nhau. Trong bài ta đọc bản trích tổng hợp đại diện cho bằng chứng hiển thị, không thực hiện các chức năng quản trị có thể thay đổi dữ liệu. [SAP Learning: Maintaining DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/maintaining-datastore-objects-advanced_b8aa7009-e9a2-4b12-a9de-f45875524fb5)

### 1.1. Ba câu hỏi thường bị nhập làm một

| Câu hỏi | Đối tượng cần quan sát | Điều một ảnh chụp chưa trả lời |
|---|---|---|
| Dữ liệu của lần nhận đã đến chưa? | Request, gói, bản ghi và vùng nhận phù hợp cấu hình | Đã có thể nhìn thấy ở báo cáo chưa |
| Trạng thái hiện hành của chứng từ là gì? | Tập dữ liệu dùng cho reporting của đúng loại aDSO | Lịch sử từng lần nhận hoặc từng lần sửa |
| Đích tiếp theo cần nhận thay đổi nào? | Luồng extraction/delta và bằng chứng đã xử lý | Đích đã áp dụng xong, đúng quyền và đúng cut chưa |

Không chọn vùng chỉ vì vùng đó đang có nhiều dòng nhất. Cũng không dùng màu xanh của request thay cho đối chiếu nội dung. Một request có thể đã hoàn tất phần nạp nhưng chưa đi qua bước cần thiết để hiện lên báo cáo của cấu hình đang xét.

### 1.2. Phạm vi của bằng chứng phải nằm trên cùng tờ đối chiếu

Một nhãn như “aDSO SALES, 7 dòng” thiếu ít nhất: hệ thống và client, phiên bản định nghĩa, loại aDSO, các thuộc tính liên quan, vùng dữ liệu, bộ lọc, điểm cắt, currency/unit và giới hạn quyền. Nếu thiếu một mục làm thay đổi cách hiểu số dòng, kết luận phải giữ ở **chưa đủ bằng chứng**, không tự điền theo kinh nghiệm từ một hệ khác.

## 2. Cấu hình quyết định ý nghĩa của vùng dữ liệu

Không có quy tắc “mọi aDSO đọc active data giống nhau”. Tài liệu SAP phân biệt cấu trúc và vai trò của inbound, active data, change log, cùng các view phục vụ reporting/extraction/external access. Sự tồn tại của một thành phần kỹ thuật không tự chứng minh nó được dùng theo cùng cách trong mọi mô hình. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

### 2.1. Đọc Standard trong đúng điều kiện của nó

Với Standard aDSO dùng Write Change Log, inbound giữ dữ liệu nhận trước khi được xử lý; active data biểu diễn trạng thái theo semantic key; change log giữ thay đổi để phục vụ delta. Trường không thuộc khóa và key figure có quy tắc cập nhật riêng, nên một dòng cùng K có thể thay thế nội dung cũ thay vì cộng thêm. Khi reporting đọc active data của trường hợp này, nạp xong và activation xong không phải cùng một mốc. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Từ đó có thể đặt câu hỏi kiểm chứng, chứ không tự thực hiện thao tác: request thuộc cut cần xét đã activation chưa, có bị lọc nhầm request không, tập K active có khớp snapshot kỳ vọng không, và ảnh thay đổi có thuộc đúng khoảng quan sát không?

### 2.2. Ma trận đọc trước khi đếm

Các dòng sau là chỉ dẫn diễn giải, không phải cấu hình được phép tự bật. Tên tùy chọn và giới hạn phải đối chiếu tài liệu đúng release.

| Cấu hình cần xác minh | Điểm đọc cần chú ý | Không được suy diễn |
|---|---|---|
| Standard có Write Change Log | Tách inbound, active và change log theo bước xử lý | Mọi aDSO đều có lịch sử cùng khả năng rollback |
| Standard không Write Change Log | Vẫn phải phân biệt dữ liệu chờ và active | Không thấy log nghĩa là activation thất bại |
| Staging, Inbound Queue Only | Vùng nhận và vai trò extraction được cấu hình | Một query tự hiểu toàn bộ phép hợp nhất ảnh nguồn |
| Staging, Compress Data | Dữ liệu trước/sau compression và đường extraction | Số dòng physical trước/sau phải bằng nhau |
| Staging, Reporting-Enabled | Có thể giữ dữ liệu nhận đồng thời có active phục vụ reporting | Cộng hai bản biểu diễn là thêm nghiệp vụ |
| Data Mart | Reporting có ngữ nghĩa hợp các phần inbound/active theo cấu hình | Chỉ đọc một phần là đã đủ hoặc áp cách overwrite của Standard |
| Direct Update | Đường ghi và điểm đọc khác các giả định hàng đợi thông thường | Phải tìm một request inbound như Standard mới coi là thành công |

SAP mô tả riêng ba biến thể Staging và việc Data Mart đọc phục vụ báo cáo từ inbound cùng active. Bảng trên dùng để ngăn việc mang cách đọc của một loại sang loại khác; không dùng nó thay hồ sơ mô hình cụ thể. [SAP Learning: Use Different Types of DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-different-types-of-datastore-objects-advanced_b1e85c00-78c4-482a-b199-d8a5fd350803)

### 2.3. Một dấu hiệu không phải là một giao diện tích hợp

Tên bảng sinh ra, hậu tố số hoặc ảnh chụp công cụ kỹ thuật có thể hỗ trợ người quản trị nhận diện cấu trúc trong đúng release. Chúng không cho phép bỏ qua interface được hỗ trợ hoặc quyền truy cập. Bài không cung cấp SQL đọc bảng vật lý, không hướng dẫn quét tên đối tượng, và không dùng một bảng sinh ra làm API ổn định cho sản phẩm dữ liệu.

Đối với công việc thật, ưu tiên chức năng display và artifact được phê duyệt phù hợp đối tượng; khi cần external access phải có tài liệu giao diện và quyền riêng. Đọc được một màn hình không đồng nghĩa được phép trích toàn bộ dữ liệu hoặc chia sẻ lịch sử chứng từ.

### 2.4. Sơ đồ chọn và nối bằng chứng

Sơ đồ dưới mô tả việc đọc gói tổng hợp, không phải chuỗi thao tác trên tenant. Nhánh thiếu ngữ cảnh dừng kết luận, không tự chuyển thành yêu cầu mở rộng quyền hoặc chạy lại tải.

```mermaid
flowchart TD
    A["Gói artifact được cấp"] --> B["Chốt object, release và cấu hình"]
    B --> C{"Đủ scope, cut và phạm vi xem?"}
    C -->|Chưa| H["HOLD và nêu bằng chứng thiếu"]
    C -->|Đủ| D["Chọn câu hỏi cần chứng minh"]
    D --> I["Lần nhận: load, package, record"]
    D --> J["Current: K và payload tại cut"]
    D --> K["Delta: cửa sổ và ảnh đóng góp"]
    I --> L["Cầu nối load với activation được cấp"]
    K --> L
    L --> M["So từng tọa độ, K, payload và dấu"]
    J --> M
    M --> N["Đối chiếu nhóm và từng currency"]
    N --> P{"Bằng chứng đủ và khớp?"}
    P -->|Có| Q["PASS trong phạm vi artifact"]
    P -->|Sai| R["FAIL kèm khóa hoặc ảnh lệch"]
    P -->|Thiếu| H
```

Ba nhánh không có nghĩa cộng ba vùng với nhau. Chúng là ba lớp bằng chứng cần nối bằng danh tính và hợp đồng; một nhánh PASS không tự kéo hai nhánh còn lại thành PASS.

## 3. Đọc khóa và dấu vết: không đánh đồng danh tính

### 3.1. Khóa nghiệp vụ, tọa độ nhận và tọa độ activation

| Loại định danh | Trả lời câu hỏi | Ví dụ thuần lab |
|---|---|---|
| K nghiệp vụ | Cùng dòng chứng từ nào trong cùng namespace? | source/client/company/year/ledger/document/item |
| Tọa độ dòng nhận | Bản ghi nào trong lần nhận/gói này? | L1/P01/001 |
| Tọa độ ảnh thay đổi | Ảnh nào trong một activation được quan sát? | A1/P01/001 |
| Event nghiệp vụ giả lập | Thay đổi nguồn nào được mô hình hóa? | e1 |
| Điểm cắt bằng chứng | Đang kết luận về trạng thái nào? | S2, sau A1 và trước L2 |

Trong tài liệu Standard aDSO, change log có khóa kỹ thuật liên quan request, package và record; active data dùng semantic key. Một K có thể xuất hiện nhiều lần ở log mà chỉ có một trạng thái active. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Các ID L1, A1, P01, e1 trong bài do tác giả tạo, không phải chuỗi TSN hợp lệ lấy từ SAP. `event` và cầu nối trong fixture là tài liệu kiểm chứng bổ sung của bài, không khẳng định là cột tiêu chuẩn tự có ở mọi change log.

### 3.2. Tại sao đếm theo document dễ sai

Document `9001` của source S4A và source S4B không phải cùng chứng từ. Trong S4A, company 1000 và company 2000 vẫn tách nhau. Hai item 001 và item 002 của cùng document cũng không được gộp khi câu hỏi là trạng thái dòng chứng từ. Mã như `001` giữ kiểu chuỗi; đổi thành số 1 không phải “làm sạch dữ liệu” vô hại.

Thêm load request vào K để tránh trùng cũng sai nếu grain yêu cầu current state. Khi đó một chứng từ sửa hai lần trở thành hai dòng active giả. Ngược lại, bỏ request khỏi tọa độ dòng nhận làm mất khả năng phân biệt hai lần giao khác nhau.

### 3.3. Đọc RECORDMODE cùng payload và hợp đồng

Tài liệu minh họa cập nhật Standard có các ảnh mới, trước thay đổi và sau thay đổi trong change log. Cần hiểu mode biểu diễn gì tại lớp đang đọc, không áp ký hiệu ảnh của log lên mọi DataSource đầu vào. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497)

Trong fixture, nguồn chỉ dùng `UPSERT` và `DELETE`; ledger kiểm chứng dùng `MINUS_OLD` và `PLUS_NEW`. Đây là **nhãn logic riêng**, không phải mã RECORDMODE SAP. Giá trị `deltaMinor` đã có dấu đóng góp; không đảo dấu lần nữa chỉ vì nhãn MINUS_OLD.

Ví dụ giá trị cũ là -20000 VND: phần loại giá trị cũ đóng góp +20000; phần thêm trạng thái mới -15000 đóng góp -15000; net là +5000. Nếu đổi cả hai thành trị tuyệt đối, bảng có thể vẫn chứa đủ K nhưng tiền và diễn giải đều sai.

## 4. Quy trình đọc bằng chứng chỉ-đọc

Quy trình này áp dụng cho gói artifact giả lập. Khi làm trên hệ thật, quyền display, phạm vi hồ sơ và nguồn được hỗ trợ cần được xác nhận riêng; bài không phải chỉ thị mở hệ hay chạy thao tác.

1. **Chốt đối tượng và định nghĩa.** Ghi landscape/client, tên kỹ thuật đối tượng, loại, release và revision cấu hình. Ghi rõ phần nào chưa có bằng chứng.
2. **Chốt câu hỏi.** Đang kiểm có nhận đủ, trạng thái hiện hành, hay delta đã cung cấp? Một gói có thể trả lời một câu mà chưa trả lời câu khác.
3. **Chốt bộ lọc và cut.** Phạm vi company/year/ledger, tập request, vùng, currency/unit, trạng thái xử lý và giới hạn số dòng hiển thị phải cùng xuất hiện trong hồ sơ.
4. **Đọc quan hệ request.** Phân biệt load request với activation request; không mặc định luôn 1:1. Ghi cầu nối do bằng chứng cung cấp, không suy từ thời gian gần nhau.
5. **So danh tính và payload.** Kiểm tọa độ kỹ thuật ở vùng nhận/log, K nghiệp vụ ở current state, rồi so từng trường có ý nghĩa.
6. **Đối chiếu nhiều tầng.** Dòng nhận → ảnh thay đổi → trạng thái → nhóm báo cáo. Không ép cùng một số đếm cho cả bốn tầng.
7. **Viết kết luận có giới hạn.** Nêu PASS gì, FAIL gì, đang HOLD vì thiếu gì; tách kết quả lab khỏi việc đã xác nhận hệ thật.

Trong Advanced View của công cụ quản lý request, tài liệu SAP phân biệt load request và activation request, đồng thời cho biết trạng thái cập nhật sang đích. Đây là lý do cần giữ hai định danh trong hồ sơ thay vì một cột “request” mơ hồ. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

### 4.1. Sáu sai lầm có thể phát hiện trước khi tính tiền

| Dấu hiệu | Vì sao chưa được kết luận | Cách sửa hồ sơ |
|---|---|---|
| Preview chỉ hiện100 dòng | Mẫu hiển thị không chứng minh tổng thể đầy đủ | Ghi giới hạn, yêu cầu manifest/count đúng scope |
| Inbound trống sau xử lý | Dữ liệu có thể đã chuyển theo cấu hình | So active/log và cầu nối request cùng cut |
| Active chưa đổi nhưng load xanh | Chưa biết bước xử lý cần thiết đã hoàn tất | Tách mốc load/activation/visibility |
| Log nhiều dòng hơn nguồn | Before/after có thể tạo nhiều ảnh cho một event | So từng contribution và K/payload |
| Log chỉ còn một khoảng thời gian | Có bộ lọc hoặc vòng đời log | Không coi khoảng còn thấy là toàn lịch sử |
| User A thấy ít hơn user B | Khác quyền hoặc phạm vi trước khi là mất dữ liệu | Giữ ngữ cảnh người xem; không mở quyền để làm số khớp |

## 5. Fixture REGION-LAB-v1: hai request, năm điểm quan sát

### 5.1. Hợp đồng giả lập

- Đối tượng logic `LAB_ADSO_CURRENT`, cấu hình học tập Standard có Write Change Log; amount là overwrite theo K và channel là thuộc tính ngoài K.
- K có bảy phần theo thứ tự `[source, client, company, year, ledger, document, item]`.
- Trong bài, client=`100`, year=`2026`, ledger=`0L`; source có S4A/S4B, company có 1000/2000. Chỉ các giá trị được liệt kê mới thuộc scope.
- `amountMinor` là chuỗi số nguyên có dấu; VND dùng đồng, USD dùng cent theo hợp đồng **lab**, không khẳng định scale của cột SAP thật.
- `channel` thuộc STORE/ONLINE; nó không nằm trong K. Đổi channel phải rút đóng góp ở nhóm cũ trước khi thêm nhóm mới.
- L1 có bốn dòng, L2 có ba dòng; mỗi load có package P01. A1 xử lý L1, A2 xử lý L2 trong mô hình này. Tính 1:1 này là dữ kiện bài, không là mặc định SAP.
- Ledger quan sát có cửa sổ **sau baseline C0**. S0 có log cửa sổ bằng 0 không khẳng định hệ thật chưa từng có log hoặc log cũ đã bị xóa.
- Không có Snapshot Support, no-op update, nhiều thay đổi cùng K trong một request, xử lý song song, lỗi một phần hoặc dữ liệu ngoài manifest. Xóa được biểu diễn tường minh.
- Việc mô hình từ chối một ca âm là tính chất hàm thuần, không phải mã lỗi hay bảo đảm transaction của SAP.

### 5.2. Danh mục K và trạng thái C0

Trong các bảng, cột ref viết tắt K nhưng phải giải mã theo bảng này trước khi kiểm trùng.

| ref | source | client | company | year | ledger | document | item | currency | amountMinor C0 | channel C0 |
|---|---|---|---|---|---|---|---|---|---:|---|
| a | S4A | 100 | 1000 | 2026 | 0L | 9001 | 001 | VND | 100000 | STORE |
| b | S4A | 100 | 1000 | 2026 | 0L | 9001 | 002 | VND | -20000 | STORE |
| c | S4A | 100 | 1000 | 2026 | 0L | 9002 | 001 | USD | 5000 | ONLINE |
| d | S4A | 100 | 2000 | 2026 | 0L | 9001 | 001 | VND | 30000 | STORE |
| e | S4B | 100 | 1000 | 2026 | 0L | 9001 | 001 | VND | 40000 | ONLINE |
| f | S4A | 100 | 1000 | 2026 | 0L | 9003 | 001 | VND | 0 | STORE |
| g | S4A | 100 | 1000 | 2026 | 0L | 9004 | 001 | — | Chưa tồn tại | — |
| h | S4A | 100 | 1000 | 2026 | 0L | 9005 | 001 | — | Chưa tồn tại | — |

C0 có sáu K hiện hữu, trong đó có một dòng zero f. VND=`100000-20000+30000+40000+0=150000`; USD=`5000` cent, tức 50,00 USD. Không có tổng chéo tiền tệ.

### 5.3. Dòng nhận trong L1 và L2

| Load | Package | Record | Event | Op lab | ref | currency mới | amountMinor mới | channel mới |
|---|---|---|---|---|---|---|---:|---|
| L1 | P01 | 001 | e1 | UPSERT | a | VND | 120000 | ONLINE |
| L1 | P01 | 002 | e2 | UPSERT | b | VND | -15000 | STORE |
| L1 | P01 | 003 | e3 | UPSERT | g | VND | 25000 | STORE |
| L1 | P01 | 004 | e4 | UPSERT | c | USD | 6500 | ONLINE |
| L2 | P01 | 001 | e5 | UPSERT | a | VND | 115000 | ONLINE |
| L2 | P01 | 002 | e6 | DELETE | d | Không có | Không có | Không có |
| L2 | P01 | 003 | e7 | UPSERT | h | VND | 0 | ONLINE |

L1/P01/001 và L2/P01/001 khác tọa độ nhận dù cùng record 001. e1 và e5 cùng K=a nhưng là hai thay đổi hợp lệ; dùng K làm event ID sẽ loại mất e5. Ngược lại, sao chép nguyên dòng L1/P01/001 hai lần vào một bản trích không trở thành hai lần nhận hợp lệ.

### 5.4. Năm điểm quan sát bắt buộc

| Stage | Sự kiện quan sát đã hoàn tất | Inbound rows | Active K | Log rows trong cửa sổ | Active VND | Active USD-cent |
|---|---|---:|---:|---:|---:|---:|
| S0 | Baseline C0 được cấp | 0 | 6 | 0 | 150000 | 5000 |
| S1 | Có L1, chưa A1 | 4 | 6 | 0 | 150000 | 5000 |
| S2 | A1 đã xử lý L1 | 0 | 7 | 7 | 200000 | 6500 |
| S3 | Có L2, chưa A2 | 3 | 7 | 7 | 200000 | 6500 |
| S4 | A2 đã xử lý L2 | 0 | 7 | 11 | 165000 | 6500 |

Đây là số chuẩn của mô hình đơn giản đã công bố, không phải công thức dự đoán số dòng physical trên mọi SAP. Ở S1, cộng inbound amount vào active cho VND 280000 và USD 11500 cent: đó là lỗi trộn after-image với trạng thái cũ, không là báo cáo cập nhật.

S3 có active 7 và inbound 3; báo cáo Standard của mô hình vẫn ở kết quả S2. Đếm inbound 3 là “chỉ nhận được ba chứng từ” cũng sai: một dòng là xóa, một dòng sửa a, một dòng tạo zero h.

## 6. Tự đối chiếu trạng thái và dấu vết trước khi đọc oracle

### 6.1. Ledger đóng góp độc lập

Mỗi dòng dưới đây chứa K/payload cần giữ; giá trị delta đã áp dấu đóng góp. Pack log cũng là P01, record tăng trong từng activation. Ledger này do bài thiết kế để kiểm phép toán, không cam kết byte-for-byte với change log SAP.

| Activation | Record | Event | Side lab | ref | currency | deltaMinor | channel |
|---|---|---|---|---|---|---:|---|
| A1 | 001 | e1 | MINUS_OLD | a | VND | -100000 | STORE |
| A1 | 002 | e1 | PLUS_NEW | a | VND | 120000 | ONLINE |
| A1 | 003 | e2 | MINUS_OLD | b | VND | 20000 | STORE |
| A1 | 004 | e2 | PLUS_NEW | b | VND | -15000 | STORE |
| A1 | 005 | e3 | PLUS_NEW | g | VND | 25000 | STORE |
| A1 | 006 | e4 | MINUS_OLD | c | USD | -5000 | ONLINE |
| A1 | 007 | e4 | PLUS_NEW | c | USD | 6500 | ONLINE |
| A2 | 001 | e5 | MINUS_OLD | a | VND | -120000 | ONLINE |
| A2 | 002 | e5 | PLUS_NEW | a | VND | 115000 | ONLINE |
| A2 | 003 | e6 | MINUS_OLD | d | VND | -30000 | STORE |
| A2 | 004 | e7 | PLUS_NEW | h | VND | 0 | ONLINE |

A1 tạo 7 contribution cho 4 dòng nhận: ba update cũ/mới và một insert. A2 tạo 4 contribution cho 3 dòng nhận: update, delete và insert zero. Không có quy tắc “mỗi event luôn đúng hai dòng”. f zero từ baseline không đổi; h zero mới có mặt trong active và ledger, dù không làm tổng tiền tăng.

Tính net A1: VND=`-100000+120000+20000-15000+25000=50000`; USD=`-5000+6500=1500`. Tính net A2: VND=`-120000+115000-30000+0=-35000`; USD=0. Baseline cộng net hai activation cho VND 165000 và USD 6500 cent.

### 6.2. Snapshot S4 độc lập

| ref | Có ở S4? | currency | amountMinor | channel | Giải thích |
|---|---|---|---:|---|---|
| a | Có | VND | 115000 | ONLINE | e1 đổi nhóm, e5 giảm tiền |
| b | Có | VND | -15000 | STORE | Giá trị âm mới từ e2 |
| c | Có | USD | 6500 | ONLINE | e4 cập nhật |
| d | Không | — | — | — | e6 xóa theo K đầy đủ |
| e | Có | VND | 40000 | ONLINE | Source khác, không được gộp với a |
| f | Có | VND | 0 | STORE | Dòng zero ban đầu vẫn tồn tại |
| g | Có | VND | 25000 | STORE | e3 tạo mới |
| h | Có | VND | 0 | ONLINE | e7 tạo mới, không phải delete |

S4 có 7 K hiện hữu và 8 K từng xuất hiện. Số dòng nhận L1/L2 tình cờ cũng bằng bảy, nhưng không phải vì “mỗi nhận tạo một current”. S0 có 6, thêm g, xóa d, thêm h nên còn 7; các update a/b/c thay trạng thái chứ không tự tăng số K.

### 6.3. Kiểm nhóm không làm mất namespace

Nhóm báo cáo kiểm chứng dùng `(source, client, company, currency, channel)`. Chỉ những nhóm có dòng current mới được liệt kê; không tự tạo nhóm cho d đã xóa.

| source | client | company | currency | channel | Dòng S4 | Tổng minor S4 |
|---|---|---|---|---|---:|---:|
| S4A | 100 | 1000 | VND | ONLINE | 2 | 115000 |
| S4A | 100 | 1000 | VND | STORE | 3 | 10000 |
| S4A | 100 | 1000 | USD | ONLINE | 1 | 6500 |
| S4B | 100 | 1000 | VND | ONLINE | 1 | 40000 |

Nếu phần MINUS_OLD của e1 dùng ONLINE thay vì STORE, tổng VND vẫn đúng, nhưng cầu nối nhóm từ C0 sai 100000 ở mỗi phía. Chỉ đối chiếu một tổng tiền sẽ không bắt được lỗi đó. Nếu bỏ f/h, tổng vẫn đúng nhưng số dòng và tập K sai.

### 6.4. Số nào không được cộng với nhau?

- Không cộng active với inbound chứa after-image rồi gọi đó là current state.
- Không cộng active với tất cả ảnh trong ledger rồi gọi đó là doanh thu đã cập nhật; ledger trong cửa sổ chỉ dùng với đúng baseline tương ứng.
- Không cộng `amountMinor` cũ trong MINUS_OLD thêm lần nữa; `deltaMinor` đã có dấu logic.
- Không cộng VND và USD-cent; quy đổi cần hợp đồng tỷ giá, ngày, làm tròn và oracle khác.
- Không cộng số dòng preview ở các bộ lọc chồng lấn để suy ra row count tổng thể.

## 7. Oracle JavaScript tự chứa, chỉ chạy trong bộ nhớ

Đoạn mã có fixture đầu vào, expected state/ledger độc lập và phản ví dụ. Không đọc/ghi file, không truy cập mạng, không có SAP SDK. Hàm `model` là mô hình logic tối giản: tải một packet vào vùng nhận, rồi biến đổi bản sao trạng thái để tạo ảnh đóng góp. Tên `stage` không là trạng thái kỹ thuật của SAP.

`validateObserved` đối chiếu snapshot quan sát với expected theo đúng stage và cấu hình lab. Nó không tự sửa candidate, không dùng candidate để tạo expected, và không kết luận dữ liệu nguồn thật đã đầy đủ. Lỗi trong mã có tiền tố LAB và chỉ phục vụ bài.

Ký hiệu rút gọn trong mã: `k` là K đầy đủ, `c` là currency, `v` là chuỗi minor có dấu, `h` là channel; `l/p/r` là load/package/record, còn `a/p/r` là activation/package/record. Trong `changes`, `v` mang nghĩa `deltaMinor` đã có dấu đóng góp, không phải amount của current state. Đổi tên cột không được làm mất sự phân biệt ấy.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const ok = (v, m) => { checks++; assert.ok(v, m); };
const eq = (a, b, m) => { checks++; assert.deepEqual(a, b, m); };
const clone = x => structuredClone(x);
const stable = x => JSON.stringify(x);
const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const fail = code => { throw new Error("LAB_" + code); };
const K = (s, co, d, i = "001") =>
  [s, "100", co, "2026", "0L", d, i];
const keys = {
  a: K("S4A", "1000", "9001"),
  b: K("S4A", "1000", "9001", "002"),
  c: K("S4A", "1000", "9002"),
  d: K("S4A", "2000", "9001"),
  e: K("S4B", "1000", "9001"),
  f: K("S4A", "1000", "9003"),
  g: K("S4A", "1000", "9004"),
  h: K("S4A", "1000", "9005")
};
function keyCheck(k) {
  if (!Array.isArray(k) || k.length !== 7 ||
      ![0,1,2,3,4,5,6].every(i => own(k,i) &&
        typeof k[i] === "string" && k[i].length > 0)) fail("KEY");
  if (!["S4A","S4B"].includes(k[0]) || k[1] !== "100" ||
      !["1000","2000"].includes(k[2]) || k[3] !== "2026" ||
      k[4] !== "0L" || !/^\d{4}$/.test(k[5]) ||
      !/^\d{3}$/.test(k[6])) fail("KEY_SCOPE");
}
const kid = k => { keyCheck(k); return stable(k); };
function money(v) {
  if (typeof v !== "string" || !/^(0|-?[1-9]\d*)$/.test(v)) fail("AMOUNT");
  const n = BigInt(v);
  if (n < -1000000000000n || n > 1000000000000n) fail("AMOUNT_RANGE");
  return n;
}
function payload(r) {
  keyCheck(r.k);
  if (typeof r.c !== "string" || !["VND","USD"].includes(r.c)) fail("CURRENCY");
  money(r.v);
  if (typeof r.h !== "string" || !["STORE","ONLINE"].includes(r.h)) fail("CHANNEL");
}
const row = (ref,c,v,h) => ({k:clone(keys[ref]),c,v,h});
const base = [
  row("a","VND","100000","STORE"),
  row("b","VND","-20000","STORE"),
  row("c","USD","5000","ONLINE"),
  row("d","VND","30000","STORE"),
  row("e","VND","40000","ONLINE"),
  row("f","VND","0","STORE")
];
const up = (l,r,e,ref,c,v,h) =>
  ({l,p:"P01",r,e,op:"UPSERT",...row(ref,c,v,h)});
const del = (l,r,e,ref) =>
  ({l,p:"P01",r,e,op:"DELETE",k:clone(keys[ref])});
const L1 = [
  up("L1","001","e1","a","VND","120000","ONLINE"),
  up("L1","002","e2","b","VND","-15000","STORE"),
  up("L1","003","e3","g","VND","25000","STORE"),
  up("L1","004","e4","c","USD","6500","ONLINE")
];
const L2 = [
  up("L2","001","e5","a","VND","115000","ONLINE"),
  del("L2","002","e6","d"),
  up("L2","003","e7","h","VND","0","ONLINE")
];
const config = {type:"STANDARD",writeChangeLog:true,
  amountUpdate:"OVERWRITE",scope:"REGION-LAB-v1",
  logWindow:"AFTER_C0",baseline:"C0"};
function unique(rows, key, code) {
  const s = new Set();
  for (const r of rows) {
    const k = key(r);
    if (s.has(k)) fail(code);
    s.add(k);
  }
}
function packet(rows, expectedLoad) {
  if (!Array.isArray(rows) || rows.length === 0) fail("PACKET");
  for (const r of rows) {
    keyCheck(r.k);
    if (r.l !== expectedLoad || r.p !== "P01" ||
        typeof r.r !== "string" || !/^\d{3}$/.test(r.r) ||
        typeof r.e !== "string" || !/^e[1-7]$/.test(r.e)) fail("COORD");
    if (r.op === "UPSERT") payload(r);
    else if (r.op !== "DELETE" ||
      ["c","v","h"].some(k => own(r,k))) fail("DELETE_SHAPE");
  }
  unique(rows,r=>stable([r.l,r.p,r.r]),"DUP_COORD");
  unique(rows,r=>r.e,"DUP_EVENT");
  unique(rows,r=>kid(r.k),"MULTI_KEY");
}
const project = r => ({k:clone(r.k),c:r.c,v:r.v,h:r.h});
function model(b, one, two) {
  b.forEach(payload);
  unique(b,r=>kid(r.k),"DUP_ACTIVE");
  packet(one,"L1"); packet(two,"L2");
  unique([...one,...two],r=>r.e,"DUP_EVENT");
  const current = new Map(b.map(r=>[kid(r.k),project(r)]));
  let inbound = [], log = [];
  const result = [];
  const snap = stage => result.push({stage,config:clone(config),
    inbound:clone(inbound),active:clone([...current.values()]),changes:clone(log)});
  function activate(rows, activation) {
    let rec = 0;
    const add = (e, side, v, r) => log.push({a:activation,p:"P01",
      r:String(++rec).padStart(3,"0"),e,side,...project(r),v});
    for (const r of rows) {
      const k = kid(r.k), old = current.get(k);
      if (r.op === "DELETE") {
        if (!old) fail("DELETE_MISSING");
        add(r.e,"MINUS_OLD",String(-money(old.v)),old);
        current.delete(k);
      } else {
        if (old) add(r.e,"MINUS_OLD",String(-money(old.v)),old);
        add(r.e,"PLUS_NEW",r.v,r);
        current.set(k,project(r));
      }
    }
    inbound = [];
  }
  snap("S0"); inbound=clone(one); snap("S1");
  activate(one,"A1"); snap("S2");
  inbound=clone(two); snap("S3"); activate(two,"A2"); snap("S4");
  return result;
}
// Independent literal expectations, not read back from model().
const E0 = clone(base);
const E2 = [row("a","VND","120000","ONLINE"),
  row("b","VND","-15000","STORE"),row("c","USD","6500","ONLINE"),
  row("d","VND","30000","STORE"),row("e","VND","40000","ONLINE"),
  row("f","VND","0","STORE"),row("g","VND","25000","STORE")];
const E4 = [row("a","VND","115000","ONLINE"),
  row("b","VND","-15000","STORE"),row("c","USD","6500","ONLINE"),
  row("e","VND","40000","ONLINE"),row("f","VND","0","STORE"),
  row("g","VND","25000","STORE"),row("h","VND","0","ONLINE")];
const ch = (a,r,e,side,ref,c,v,h) =>
  ({a,p:"P01",r,e,side,...row(ref,c,v,h)});
const G1 = [
  ch("A1","001","e1","MINUS_OLD","a","VND","-100000","STORE"),
  ch("A1","002","e1","PLUS_NEW","a","VND","120000","ONLINE"),
  ch("A1","003","e2","MINUS_OLD","b","VND","20000","STORE"),
  ch("A1","004","e2","PLUS_NEW","b","VND","-15000","STORE"),
  ch("A1","005","e3","PLUS_NEW","g","VND","25000","STORE"),
  ch("A1","006","e4","MINUS_OLD","c","USD","-5000","ONLINE"),
  ch("A1","007","e4","PLUS_NEW","c","USD","6500","ONLINE")
];
const G2 = [
  ch("A2","001","e5","MINUS_OLD","a","VND","-120000","ONLINE"),
  ch("A2","002","e5","PLUS_NEW","a","VND","115000","ONLINE"),
  ch("A2","003","e6","MINUS_OLD","d","VND","-30000","STORE"),
  ch("A2","004","e7","PLUS_NEW","h","VND","0","ONLINE")
];
const expected = [
  {stage:"S0",inbound:[],active:E0,changes:[]},
  {stage:"S1",inbound:L1,active:E0,changes:[]},
  {stage:"S2",inbound:[],active:E2,changes:G1},
  {stage:"S3",inbound:L2,active:E2,changes:G1},
  {stage:"S4",inbound:[],active:E4,changes:[...G1,...G2]}
].map(s=>({...clone(s),config:clone(config)}));
const canon = (rows, key) => rows.map(r=>[key(r),r])
  .sort((a,b)=>a[0].localeCompare(b[0])).map(x=>x[1]);
const ak = r=>kid(r.k);
const ik = r=>stable([r.l,r.p,r.r]);
const ck = r=>stable([r.a,r.p,r.r]);
function validateObserved(s, ex) {
  if (s.stage !== ex.stage || stable(s.config)!==stable(ex.config)) fail("CONTEXT");
  if (![s.inbound,s.active,s.changes].every(Array.isArray)) fail("REGION");
  for (const r of s.active) payload(r);
  unique(s.active,ak,"DUP_ACTIVE");
  unique(s.inbound,ik,"DUP_COORD");
  unique(s.changes,ck,"DUP_LOG_COORD");
  if (stable(canon(s.inbound,ik))!==stable(canon(ex.inbound,ik))) fail("INBOUND_DIFF");
  if (stable(canon(s.active,ak))!==stable(canon(ex.active,ak))) fail("ACTIVE_DIFF");
  if (stable(canon(s.changes,ck))!==stable(canon(ex.changes,ck))) fail("LOG_DIFF");
  return true;
}
function totals(rows) {
  const result = {VND:0n,USD:0n};
  rows.forEach(r=>{ payload(r); result[r.c]+=money(r.v); });
  return {VND:String(result.VND),USD:String(result.USD)};
}
function groups(rows) {
  const m = new Map();
  for (const r of rows) {
    payload(r);
    const g=stable([r.k[0],r.k[1],r.k[2],r.c,r.h]);
    const v=m.get(g)||{count:0,sum:0n};
    v.count++;v.sum+=money(r.v);m.set(g,v);
  }
  return [...m].sort((a,b)=>a[0].localeCompare(b[0]))
    .map(([g,v])=>[JSON.parse(g),v.count,String(v.sum)]);
}
const inputsBefore=stable([base,L1,L2]);
const actual=model(base,L1,L2);
actual.forEach((s,i)=>ok(validateObserved(s,expected[i]),"STAGE_"+i));
eq(actual.map(s=>[s.inbound.length,s.active.length,s.changes.length]),
  [[0,6,0],[4,6,0],[0,7,7],[3,7,7],[0,7,11]],"COUNTS");
eq(actual.map(s=>totals(s.active)),[
  {VND:"150000",USD:"5000"},{VND:"150000",USD:"5000"},
  {VND:"200000",USD:"6500"},{VND:"200000",USD:"6500"},
  {VND:"165000",USD:"6500"}],"ACTIVE_TOTALS");
eq(totals([...actual[1].active,...actual[1].inbound]),
  {VND:"280000",USD:"11500"},"WRONG_UNION_DIAGNOSTIC");
eq(groups(actual[4].active),[
  [["S4A","100","1000","USD","ONLINE"],1,"6500"],
  [["S4A","100","1000","VND","ONLINE"],2,"115000"],
  [["S4A","100","1000","VND","STORE"],3,"10000"],
  [["S4B","100","1000","VND","ONLINE"],1,"40000"]],"FINAL_GROUPS");
const signed = actual[4].changes;
eq(totals(signed),{VND:"15000",USD:"1500"},"WINDOW_NET");
eq(totals([...base,...signed]),totals(actual[4].active),"BASELINE_PLUS_LOG");
const nonzero=actual[4].active.filter(r=>r.v!=="0");
eq(nonzero.length,5,"ZERO_COUNT");
eq(totals(nonzero),totals(actual[4].active),"ZERO_HIDES_IN_SUM");
function badObserved(stage, mutate, code) {
  const candidate=clone(actual[stage]);mutate(candidate);
  const before=stable(candidate);
  checks++;assert.throws(()=>validateObserved(candidate,expected[stage]),
    e=>e.message==="LAB_"+code);
  eq(stable(candidate),before,"BAD_CANDIDATE_NOT_REPAIRED");
}
badObserved(4,s=>{s.active=s.active.filter(r=>r.v!=="0");},"ACTIVE_DIFF");
badObserved(4,s=>{s.active[0].v="114000";s.active[1].v="-14000";},"ACTIVE_DIFF");
badObserved(4,s=>{s.active[0].k[5]="9999";},"ACTIVE_DIFF");
badObserved(4,s=>{s.active.push(clone(s.active[0]));},"DUP_ACTIVE");
badObserved(1,s=>{s.inbound.push(clone(s.inbound[0]));},"DUP_COORD");
badObserved(4,s=>{s.changes.push(clone(s.changes[0]));},"DUP_LOG_COORD");
badObserved(4,s=>{s.changes[0].h="ONLINE";},"LOG_DIFF");
badObserved(4,s=>{s.changes[2].v="-20000";},"LOG_DIFF");
badObserved(4,s=>{s.changes[7].a="A1";},"DUP_LOG_COORD");
badObserved(3,s=>{s.active=clone(E4);},"ACTIVE_DIFF");
badObserved(2,s=>{s.config.writeChangeLog=false;},"CONTEXT");
badObserved(4,s=>{s.config.logWindow="ALL_HISTORY";},"CONTEXT");
badObserved(4,s=>{s.active[0].c=["VND"];},"CURRENCY");
badObserved(4,s=>{s.active[0].v=115000;},"AMOUNT");
badObserved(4,s=>{delete s.active[0].k[3];},"KEY");
badObserved(4,s=>{s.active[0].k[1]="200";},"KEY_SCOPE");
const rejectedPacket=clone(L2);rejectedPacket[1].v="0";
checks++;assert.throws(()=>model(base,L1,rejectedPacket),
  e=>e.message==="LAB_DELETE_SHAPE");
const missingDelete=clone(L2);missingDelete[1].k=K("S4A","2000","9999");
checks++;assert.throws(()=>model(base,L1,missingDelete),
  e=>e.message==="LAB_DELETE_MISSING");
eq(stable([base,L1,L2]),inputsBefore,"INPUTS_IMMUTABLE");
console.log("REGION-LAB-v1 PASS",checks,"checks; stages=5; final=7; log=11");
```

### 7.1. Đọc kết quả theo phạm vi đúng

Kết quả mong đợi của đoạn mã là `REGION-LAB-v1 PASS 48 checks; stages=5; final=7; log=11`. Có 16 biến thể snapshot sai và hai packet sai được từ chối; các kiểm còn lại bao gồm trạng thái chuẩn, số đếm, tiền, nhóm và tính bất biến đầu vào. Hai con số 7 current và 11 contribution không phải số lần kiểm thử.

Oracle đối chiếu cả record-level payload chứ không chỉ COUNT/SUM. Nó chứng minh các mảng fixture đi qua hàm logic đã cho tạo đúng năm snapshot chuẩn và những biến thể sai được phát hiện. Nó không kiểm thứ tự khóa object tùy ý của một bộ tích hợp; các bản ghi đầu vào ở đây có schema/cách dựng đã công bố. `stable` là serial hóa JSON trong fixture, không là chữ ký kiểm toán hoặc định dạng chuẩn đa ngôn ngữ.

Kiểm nhóm ở đây độc lập với một tổng tiền, nhưng expected nguồn vẫn là dữ kiện bài. Không có phép kiểm trong bộ nhớ nào tự chứng minh đã nhận đủ mọi trang dữ liệu từ SAP. Manifest thật, quyền, tính nhất quán khi đọc và cut hệ thật vẫn cần bằng chứng riêng.

Các lỗi sai kiểu, array có slot khuyết, currency là array và DELETE chứa payload được từ chối theo hợp đồng lab. Điều đó tránh một số kết luận giả do JavaScript ép kiểu, không phải tuyên bố rằng SAP có các lỗi ấy. Biên số trong `money` là giới hạn bài tập; không thay kiểm precision/scale/overflow của đích vật lý.

### 7.2. Những khả năng không được mô phỏng

| Khả năng | Trạng thái bằng chứng trong bài |
|---|---|
| Activation/compression SAP thật | NOT_EXECUTED |
| Serialization, khóa, tính nhất quán đọc đồng thời | NOT_TESTED |
| Hợp nhiều load request trong một activation | Không thuộc fixture |
| Request lỗi một phần, error stack và repair | Không thuộc fixture |
| No-op update, tối ưu số ảnh physical theo release | Không suy từ11 ledger logic |
| Delta subscription, extraction thực và target consumption | NOT_EXECUTED |
| Retention, housekeeping, rollback thật | Không thực hiện |
| Phân quyền display/extract và quyền người xem báo cáo | Chưa xác minh trên SAP |

## 8. Từ artifact vùng dữ liệu tới kết luận báo cáo

### 8.1. Hồ sơ đọc mẫu cho S4

```text
Artifact: REGION-LAB-v1 / observation S4 / synthetic only.
Object: LAB_ADSO_CURRENT; model STANDARD + Write Change Log.
Update: amount OVERWRITE; channel outside semantic key.
Scope: listed S4A/S4B, client100, companies1000/2000, year2026, ledger0L.
Baseline: C0; change window AFTER_C0; no claim about earlier history.
Bridge: L1 -> A1; L2 -> A2, as explicitly supplied by this lab.
Inbound: 0 at S4; Active: 7 K; scoped changes: 11 contributions.
Currency: VND165000; USD6500 cent, not a combined total.
Full-key/payload diff to E4: missing0/extra0/changed0; duplicates0.
Groups: 4; counts 1/2/3/1 in oracle order with exact signed totals.
Conclusion: PASS for supplied offline artifacts and model.
Unverified: SAP runtime/source completeness/permissions/target extraction.
```

“Inbound 0” ở dòng kết luận không đứng riêng. Nó có ý nghĩa vì cùng hồ sơ có bước S1/S3, cầu nối A1/A2 và snapshot active/log. Nếu chỉ nhận ảnh S4 trống inbound mà thiếu các artifact khác, phải HOLD câu hỏi “L2 đã được xử lý đầy đủ chưa?”.

### 8.2. Ngoại lệ: log không có phần ta cần

Một người gửi active S4 đúng 7 dòng nhưng log chỉ còn A2. Có ít nhất hai khả năng cần phân biệt: bản trích chỉ lọc A2, hoặc lịch sử trong phạm vi đã không còn sẵn có. Không tự chọn khả năng nào bằng cảm giác.

Với gói đó, vẫn có thể đối chiếu current state S4 với E4 nếu snapshot có đủ ngữ cảnh. Không thể dùng riêng log A2 cộng C0 để ra S4; thiếu A1. Cầu nối hợp lệ là E2 cộng net A2 nếu E2 được cấp độc lập, hoặc đủ G1+G2 cộng C0. Kết luận chỉ ghi điều được chứng minh, không tự tạo ảnh log cũ từ active rồi gọi đó là log gốc.

### 8.3. Ngoại lệ: có số nhưng sai scope

Nếu bản trích active chỉ có S4A, dòng e source S4B không xuất hiện. Tổng VND lúc đó 125000, số dòng 6; chưa thể gọi là mất 40000 nếu scope cố ý loại S4B. Phải so scope trước khi so tiền. Nếu scope ghi cả hai source mà bản trích thiếu e, đó mới là ứng viên không khớp hợp đồng được cấp.

Tương tự, quyền của người xem có thể làm phạm vi dữ liệu nhỏ hơn. Không yêu cầu mở rộng quyền để “cho đủ bảng”; giữ nguyên giới hạn được phép và ghi rằng chưa có bằng chứng cho phạm vi rộng hơn.

### 8.4. Khi nhìn thấy FULL không được tự suy ra delete

Fixture dùng DELETE tường minh cho d. Với nguồn chỉ cấp FULL hiện trạng, Snapshot Support là một cơ chế khác và phải có điều kiện đầy đủ cùng phạm vi. Thiếu một partition không phải bằng chứng các dòng của partition đã bị xóa. Tài liệu Standard aDSO cảnh báo về việc thiếu record trong mỗi lần nạp của tình huống snapshot. [SAP Help: Standard DataStore Object, tài liệu BW/4HANA 2023](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html)

Ví dụ độc lập, không cộng vào REGION-LAB-v1: current có A100/B50, bản FULL mới chỉ thấy A120. Nếu có chứng minh complete cùng scope thì B có thể là dòng biến mất theo cơ chế snapshot được cấu hình. Nếu thiếu partition của B, trạng thái sau khi có đủ dữ liệu có thể là A120/B50=170; kết luận tổng 120 sẽ thiếu 50. Bài không bật tùy chọn hay nạp dữ liệu để thử hai trường hợp.

## 9. Vòng đời dấu vết và quyền xem không phải việc phụ

### 9.1. Active data không thay toàn bộ lịch sử

Ở S4, a có 115000 ONLINE không chứa trạng thái 100000 STORE ban đầu. Active đủ để trả lời một số câu hỏi current, nhưng không đủ tái dựng mọi mốc hoặc chứng minh từng lần nhận. Ledger logic có thể giải thích đường biến đổi vì còn C0 và đầy đủ G1/G2. Nếu thiếu baseline, net ledger 15000 VND không phải current 165000.

Một gói audit cần xác định rõ nguồn bằng chứng và thời hạn lưu được phép. Không tự kéo dài retention raw/log, không sao chép lịch sử sang nơi khác chỉ vì “có thể cần”, và không coi change log là nơi lưu mọi sự kiện nghiệp vụ vô thời hạn.

### 9.2. Request-based lineage có thể thay đổi sau xử lý

Tài liệu quản trị phân biệt Standard delta harmonization với Data Mart compression và giới hạn khả năng xem/xóa theo request sau compression. Vì vậy, việc đọc request-level history không thể được đảm bảo chỉ từ câu “đối tượng là aDSO”. Phục hồi request đã activation ở Standard yêu cầu cấu hình Write Change Log và còn phụ thuộc quan hệ với các request/đích liên quan; không kế thừa khả năng đó cho Data Mart. Bài không thực hiện hoặc khuyên xóa bất kỳ request nào. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

Nếu bằng chứng cần theo từng load không còn ở lớp hiện tại, ghi rõ giới hạn và nguồn artifact thay thế được chấp thuận. Không dựa vào số thứ tự request gần nhau để suy nguồn gốc, không sửa mốc thời gian để nối dữ liệu.

### 9.3. Truy vết không được mở rộng audience

Một người được xem nhóm báo cáo có thể chưa được xem từng chứng từ, giá trị cũ hoặc source khác. Cầu nối drill-through phải giữ quyền theo từng lớp; một file export lịch sử cũng có thể nhạy cảm hơn báo cáo hiện tại. Gói bàn giao dùng ID tổng hợp trong bài, không cần tài khoản, endpoint hay dữ liệu cá nhân.

Khi cần artifact thật cho công việc khác, chỉ thu thập phạm vi cần thiết và đã được phép, giữ người nhận phù hợp, che thông tin không cần thiết, đồng thời phân biệt chứng cứ gốc với bảng diễn giải do người phân tích tạo.

## 10. Sản phẩm mẫu: hồ sơ đọc vùng REGION-READ-06

### 10.1. Bối cảnh và dữ kiện bàn giao

Nhóm báo cáo nhận gói REGION-LAB-v1 và cần giải thích vì sao inbound S4 trống nhưng báo cáo có bảy dòng, trong khi ledger cửa sổ có mười một ảnh. Người phụ trách giả lập là **Data Reviewer**, chỉ được xử lý artifact tổng hợp đã cấp. Không có metadata landscape thật, quyền SAP hoặc kết quả extraction của đích tiếp theo.

Đầu vào gồm config Standard có Write Change Log/amount OVERWRITE, danh mục K và C0 ở mục 5.2, L1/L2 ở mục 5.3, năm stage ở mục 5.4, manifest contribution và snapshot độc lập ở mục 6. Gói không chứa quyền chạy tải hay tái tạo log. Mục tiêu là chấp nhận **diễn giải của gói** chứ không ký nghiệm thu hệ SAP.

### 10.2. Sản phẩm đầu ra hoàn chỉnh

| Trường hồ sơ REGION-READ-06 | Giá trị và kết luận đã điền |
|---|---|
| Câu hỏi | Giải thích trạng thái S4 và đường biến đổi từ C0 trong cửa sổ AFTER_C0 |
| Đối tượng/cấu hình lab | LAB_ADSO_CURRENT; STANDARD; Write Change Log=true; amount OVERWRITE; channel ngoài K |
| Scope | S4A/S4B, client100, company1000/2000, year2026, ledger0L; chỉ dữ liệu đã kê |
| K hiện trạng | source/client/company/year/ledger/document/item, giữ mã chuỗi và số không đầu |
| Cầu nối được cấp | L1 gồm e1–e4 → A1; L2 gồm e5–e7 → A2; đây là quan hệ lab, không giả định chung 1:1 |
| Cut/cửa sổ | S4 sau A2; baseline C0; chỉ log AFTER_C0; không tuyên bố toàn lịch sử |
| Năm vector inbound/current/log | S0=0/6/0; S1=4/6/0; S2=0/7/7; S3=3/7/7; S4=0/7/11 |
| Hiện trạng S4 | a115000 ONLINE; b−15000 STORE; c6500 USD-cent ONLINE; e40000 ONLINE; f0 STORE; g25000 STORE; h0 ONLINE; d vắng |
| Đơn vị tiền | a/b/e/f/g/h là VND; c là USD-cent; tổng S4=165000 VND và 6500 USD-cent, không cộng chung |
| Nhóm S4 | S4A/100/1000/USD/ONLINE:1/6500; VND/ONLINE:2/115000; VND/STORE:3/10000; S4B/100/1000/VND/ONLINE:1/40000 |
| Dấu vết | A1 có 7 đóng góp, net +50000 VND/+1500 USD-cent; A2 có 4, net −35000 VND/0 USD; tổng cửa sổ +15000/+1500 |
| Đối chiếu chi tiết | Tất cả K/payload current khớp E4; toàn tọa độ và payload ledger khớp G1+G2; không missing/extra/duplicate/changed trong gói chuẩn |
| Phán quyết | PASS_ARTIFACT_ONLY cho current S4 và bridge C0→S4 được cấp; inbound 0 không được dùng độc lập làm bằng chứng hoàn tất |
| Chưa được xác nhận | Đầy đủ nguồn thật, metadata/release thật, runtime SAP, quyền display/extract, target consumption, đồng thời, retention và hiệu năng |

Để người khác kiểm lại, hồ sơ tham chiếu bảng K ở mục 5.2 thay vì chỉ giữ các ref a–h, và giữ riêng expected snapshot/manifest với artifact ứng viên. Trên dữ liệu thật, việc lưu và chia sẻ các artifact còn phải theo đúng phạm vi người nhận và thời hạn được phê duyệt; hồ sơ này không cấp thêm quyền.

### 10.3. Năm lý do thiết kế

1. **Tách ba vùng để không nhân tiền.** S1 có 4 inbound nhưng active vẫn C0; cộng hai vùng tạo 280000 VND/11500 USD-cent sai câu hỏi. Hồ sơ giữ ba số đếm thay vì một cột “rows”.
2. **Giữ K và tọa độ riêng.** e1/e5 cùng a nhưng khác lần sửa; L1/P01/001 khác L2/P01/001. Cùng K không phải trùng nhận, còn trùng tọa độ trong bản trích phải bị phát hiện.
3. **Giữ baseline/cửa sổ để giải thích net.** Ledger chỉ +15000 VND, không phải current 165000. Phải có C0 hoặc checkpoint độc lập thích hợp mới nối được trạng thái.
4. **Giữ thuộc tính của phần loại.** e1 cần loại a ở STORE rồi thêm ONLINE; một net currency đúng vẫn có thể phân bổ sai kênh. Manifest từng contribution chặn lỗi tổng khớp nhưng sai nhóm.
5. **Tách PASS và phần chưa biết.** Đủ fixture không chứng minh request đã đến đích hoặc quyền người xem thật. Nhờ vậy báo cáo không biến một phép kiểm bộ nhớ thành chấp thuận vận hành.

### 10.4. Ngoại lệ và tiêu chí nghiệm thu

Nếu chỉ còn G2, giữ PASS current khi E4 có đủ ngữ cảnh nhưng không PASS bridge C0→S4; thiếu G1 thì nêu rõ thiếu artifact hoặc dùng E2 độc lập để giới hạn lại câu hỏi E2→S4. Nếu scope chỉ S4A, so trong scope đó trước khi nói mất e/S4B; không tự yêu cầu thêm quyền. Nếu một FULL thiếu partition, không suy delete từ absence và không áp kết luận fixture DELETE sang Snapshot Support.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Đủ config, scope/cut, C0, L1/L2, năm stage và manifest độc lập | Đối chiếu gói chuẩn | Các vector 0/6/0 →4/6/0 →0/7/7 →3/7/7 →0/7/11 khớp; PASS chỉ trong lab |
| AC2 | S4 chuẩn và E4 | So từng K/payload rồi tổng nhóm | Đủ 7 current, d vắng, f/h zero còn; bốn nhóm và 165000 VND/6500 USD-cent khớp |
| AC3 | C0 cùng đầy đủ G1+G2 | Kiểm từng ảnh rồi cộng net theo nhóm | Có 11 contribution; phần loại e1 giữ STORE, e2 có +20000; C0+net khớp S4 |
| AC4 | Active chuẩn nhưng log chỉ G2 | Yêu cầu chứng minh cửa sổ AFTER_C0 | Không PASS bridge đầy đủ; ghi thiếu G1, không tạo log lịch sử từ current |
| AC5 | Ứng viên bỏ f/h hoặc đổi source trong K | So tập khóa/multiplicity trước tổng | FAIL vì thiếu hoặc sai danh tính dù một tổng tiền có thể vẫn đúng |
| AC6 | FULL riêng A120 nhưng partition B chưa tới | Đánh giá bằng chứng B bị xóa | HOLD tính đầy đủ; chưa suy removal; nếu B50 vẫn có thì tổng đầy đủ 170, không cộng ví dụ này vào REGION-LAB-v1 |

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn vùng theo số dòng lớn nhất | Trộn lần nhận, hiện trạng và ảnh thay đổi, sai grain | Ghi câu hỏi và config trước; S4 giữ riêng inbound 0/current 7/log 11 |
| Inbound 0 nên kết luận mọi bước hoàn tất | Mất quan hệ load/activation, có thể đang lọc sai cut | Đòi cầu nối được cấp và snapshot active/log cùng scope; thiếu thì HOLD |
| Cộng active với inbound after-image | Cộng trạng thái cũ với ảnh thay thế; S1 thành 280000 VND | Đối chiếu từng lớp riêng; current S1 vẫn 150000 VND/5000 USD-cent |
| Dùng K làm event ID hoặc request làm K current | Loại mất cập nhật e5 hoặc tạo nhiều current cho a | Dùng K cho trạng thái; load/package/record cho lần nhận và bridge riêng |
| Đảo dấu MINUS_OLD thêm lần nữa hoặc dùng channel mới cho ảnh cũ | Sai net hoặc sai phân bổ dù currency total khớp | Giữ delta đã ký dấu và payload cũ: e2 loại số âm thành +20000; e1 loại STORE |
| Chỉ kiểm COUNT/SUM, bỏ dòng zero | f/h biến mất mà tiền vẫn đúng; sai completeness | So toàn K/payload và count; S4 đủ 7 chứ không phải 5 |
| Dùng log A2 với C0 để chứng minh cả cửa sổ | Thiếu A1 hoặc không biết filter/retention | Giữ cửa sổ rõ; bổ sung artifact gốc được phép hoặc E2 độc lập và thu hẹp kết luận |
| Coi bảng sinh ra là API hoặc mở thêm quyền để khớp số | Bỏ qua giao diện được hỗ trợ và audience của chứng từ/lịch sử | Dùng artifact/display được phép; ghi giới hạn scope/quyền, không tự truy cập bảng vật lý hay sửa quyền |

## Bài thực hành

Các bài dùng độc lập đúng REGION-LAB-v1, trừ bài 6 có nêu rõ ví dụ FULL riêng. Không cộng dữ kiện của các biến thể vào một trạng thái mới.

### Bài 1. Giải thích ba số đếm

Đầu vào: S1=(inbound 4, active 6, log 0) và S2=(0, 7, 7). Hãy giải thích từng thay đổi từ L1/e1–e4. Tính active VND/USD-cent và chỉ ra vì sao log 7 không phải bảy chứng từ mới.

Đầu ra: bảng hai stage, diễn giải cho insert/update, và một câu giới hạn về số dòng physical SAP.

### Bài 2. Bù trừ tiền nhưng vẫn sai

Đầu vào: từ E4, giảm a đi 1000 và tăng b thêm 1000; không đổi K, currency hoặc channel. Hãy tính COUNT và tổng theo currency, rồi chỉ ra phép đối chiếu nào phát hiện sai. Có đủ kết luận bằng tổng nhóm không?

Đầu ra: hai payload sai, các chỉ số vẫn khớp và quyết định nghiệm thu.

### Bài 3. Dấu và nhóm của phần loại

Đầu vào: ledger A1. Một người đổi MINUS_OLD của e1 sang channel ONLINE, và đổi MINUS_OLD của e2 thành -20000. Xét hai biến thể độc lập.

Đầu ra: với từng biến thể, tính ảnh hưởng tổng currency/nhóm, chỉ ra payload tham chiếu đúng và phép kiểm phải thất bại.

### Bài 4. Dòng zero và namespace

Đầu vào: S4. Một bản trích bỏ f/h; bản khác bỏ source khỏi K rồi gộp a với e. Không chạy lại SAP.

Đầu ra: giải thích vì sao bản thứ nhất vẫn giữ tổng tiền nhưng sai completeness; chỉ ra hai dòng va chạm ở bản thứ hai và thông tin không thể suy ngược từ một tổng gộp.

### Bài 5. Current đúng nhưng log thiếu

Đầu vào: active E4 có đủ ngữ cảnh, log chỉ có G2, baseline chỉ có C0. Người gửi kết luận “đã truy vết đầy đủ hai request vì current đúng”.

Đầu ra: kết luận nào có thể PASS, kết luận nào HOLD/FAIL theo gói yêu cầu, và ít nhất hai artifact có thể bổ sung mà không bịa lịch sử. Không đề xuất thay retention hoặc chạy rollback.

### Bài 6. FULL và giới hạn cấu hình

Đầu vào riêng: current A100/B50; bản FULL mới chỉ A120, nhưng manifest ghi partition B chưa đến. Đồng thời một ảnh chụp mô hình khác có loại Data Mart và không có change log được dùng.

Đầu ra: vì sao chưa chứng minh B bị xóa; số 170 có thể xuất hiện thế nào khi nhận đủ; vì sao không dùng bài Standard để khẳng định Data Mart phải có cùng vùng log hoặc rollback.

### Bài 7. Viết phiếu đọc artifact

Đầu vào: toàn bộ gói S0–S4. Viết phiếu tối đa 15 dòng có object/config, scope/cut, cửa sổ log, hai loại request, counts, hai currency, kiểm K/payload, giới hạn quyền/runtime và quyết định.

Đầu ra phải tách “đã kiểm fixture” với “chưa xác minh SAP thật”; không dùng ID lab làm TSN thật.

### Bài 8. Phản chứng oracle

Đầu vào: một candidate S4 thay currency của a bằng array `["VND"]`, một candidate khác tạo slot khuyết ở year của K, và một packet DELETE chứa amount 0. Xét độc lập từng ca.

Đầu ra: dự đoán mã lỗi lab, giải thích guard cần thiết và điều kết quả không chứng minh về dữ liệu SAP.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở tám đáp án để đối chiếu sau khi tự giải</summary>

### Đáp án 1

| Stage | Inbound | Active K | Log cửa sổ | Active VND | Active USD-cent |
|---|---:|---:|---:|---:|---:|
| S1 | 4 | 6 | 0 | 150000 | 5000 |
| S2 | 0 | 7 | 7 | 200000 | 6500 |

S1 giữ C0: sáu K, 150000 VND và 5000 USD-cent. L1 có ba update a/b/c và insert g nên sau A1 có 7 K. Ba update tạo sáu contribution, insert tạo một, tổng 7. Inbound của packet L1 không còn trong stage S2 của mô hình. Không suy tất cả SAP có cùng số ảnh hoặc cùng cách gộp request từ kết quả này.

### Đáp án 2

a thành 114000, b thành -14000. Vẫn 7 dòng, VND 165000/USD 6500 cent. Vì a ONLINE và b STORE, tổng nhóm của hai nhóm VND S4A thay 1000 mỗi phía nên kiểm nhóm phát hiện; nhưng kiểm từng payload mới chỉ rõ hai K sai. Nếu chọn một ca bù trừ trong cùng nhóm thì cả nhóm cũng có thể khớp, nên nhóm không thay đối chiếu từng dòng.

### Đáp án 3

Đổi channel ảnh loại e1 không đổi net currency, nhưng C0+ledger giữ thừa 100000 ở STORE và thiếu 100000 ở ONLINE so với nhóm chuẩn. Payload cũ của a là STORE; log cần giữ đúng thuộc tính cũ. Đảo sai dấu e2 từ +20000 thành -20000 làm net VND giảm 40000, nên tổng cuối ứng viên 125000 thay 165000. Hai ca đều LOG_DIFF, không cần sửa số chuẩn để làm chúng qua kiểm.

### Đáp án 4

Bỏ hai dòng zero làm active còn 5 K nhưng tiền vẫn 165000 VND/6500 USD-cent. Sai tập K và count nên không PASS completeness. a và e trùng client/company/year/ledger/document/item nếu bỏ source; một dòng S4A có 115000 và một dòng S4B có 40000 không phải một chứng từ 155000. Một tổng gộp không khôi phục được danh tính và payload riêng của hai nguồn.

### Đáp án 5

Có thể PASS đối chiếu current E4 trong phạm vi bằng chứng của E4; chưa PASS truy vết đầy đủ cửa sổ sau C0. Nếu hợp đồng bắt buộc G1+G2, bộ log thiếu là FAIL so hợp đồng; nếu chưa rõ do bộ lọc hay retention thì nguyên nhân HOLD. Có thể bổ sung G1 gốc trong phạm vi được phép, hoặc cấp E2 độc lập và giới hạn kết luận chỉ E2→E4 qua G2. Không tạo G1 “suy ra” rồi gọi nó là log gốc.

### Đáp án 6

FULL thiếu partition chưa chứng minh tập current đầy đủ; B có thể vẫn 50, khi bổ sung thì tổng 120+50=170. Không suy removal hay chạy Snapshot Support từ manifest chưa hoàn tất. Data Mart có ngữ nghĩa và vùng sử dụng khác Standard; không thấy log được dùng chưa phải lỗi, và khả năng rollback theo request sau xử lý không được kế thừa từ Standard có Write Change Log.

### Đáp án 7

Một phiếu hoàn chỉnh trong giới hạn 15 dòng có thể viết như sau:

```text
Hồ sơ: REGION-READ-06; reviewer: Data Reviewer giả lập.
Object: LAB_ADSO_CURRENT; STANDARD/Write Change Log/OVERWRITE.
K: source/client/company/year/ledger/document/item; channel ngoài K.
Scope: S4A/S4B,client100,company1000/2000,year2026,ledger0L.
Cut: S4 sau A2; baseline C0; log window AFTER_C0.
Bridge được cấp: L1/e1–e4→A1; L2/e5–e7→A2; không suy TSN thật.
Vector inbound/current/log: S0=0/6/0,S1=4/6/0,S2=0/7/7,S3=3/7/7,S4=0/7/11.
S4: 7 K current/8 ever; d vắng,f/h zero còn; K/payload khớp E4.
S4 money: VND165000; USD6500cent=65,00USD; không cộng chéo.
4 nhóm: S4A/USD/ONLINE1/6500,VND/ONLINE2/115000,VND/STORE3/10000;S4B/VND/ONLINE1/40000.
11 contribution đúng manifest; net VND15000/USD1500cent, C0+net=S4.
Kết luận: PASS_ARTIFACT_ONLY current và bridge đầy đủ được cấp.
Chưa xác minh: source completeness/runtime/quyền/đích/đồng thời/hiệu năng SAP.
Chỉ artifact tổng hợp; không truy cập bảng vật lý hay thay cấu hình/quyền.
```

Phiếu giữ cut, K, window, counts và đơn vị vì mỗi loại trả lời câu hỏi khác nhau. “Bảy current” không được thay cho “bảy dòng nhận”; quyền của người nhận và bằng chứng nguồn thật vẫn chưa được chứng minh.

### Đáp án 8

Currency array bị LAB_CURRENCY; key slot khuyết bị LAB_KEY; DELETE kèm amount bị LAB_DELETE_SHAPE. Kiểm kiểu và miền bảo đảm currency là chuỗi mã hợp lệ; kiểm từng own index chặn array hole bị `.every` bỏ qua; shape delete chặn nhập nhằng zero với absence. Đây là hợp đồng object trong JavaScript của bài, không là báo cáo lỗ hổng hay xác nhận schema nguồn SAP thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một K xuất hiện hai lần trong dấu vết chưa đủ kết luận có hai chứng từ hoặc lỗi trùng?
2. Tại sao ID load request và activation request cần được giữ riêng dù fixture cho quan hệ 1:1?
3. Inbound trống có thể chứng minh điều gì nếu không có config, bộ lọc và điểm cắt?
4. Vì sao cần thuộc tính cũ khi một bản ghi chuyển channel nhưng tổng tiền không đổi?
5. Không thấy log có luôn là lỗi hay có nghĩa được phép dựng lại log từ active không?
6. Dùng view/giao diện được hỗ trợ có tự chứng minh quyền xem chứng từ và quyền xem lịch sử không?
7. Oracle PASS 48 checks còn thiếu những bằng chứng nào trước khi xác nhận báo cáo SAP thật?

<details>
<summary>Mở bảy đáp án tự kiểm tra</summary>

1. K định danh current, còn nhiều ảnh có thể là before/after hoặc các lần sửa hợp lệ. Phải đọc tọa độ, mode, payload và cut; e1/e5 cùng a không phải cùng event.
2. Load đo lần nhận, activation đo bước xử lý; quan hệ thực có thể không 1:1. Giữ bridge theo evidence ngăn gán sai ảnh hoặc khẳng định hoàn tất chỉ từ một ID.
3. Chỉ chứng minh bản trích đang thấy không có dòng. Không đủ biết đã xử lý, khác bộ lọc, khác loại aDSO hay thiếu quyền; thiếu ngữ cảnh thì HOLD kết luận rộng hơn.
4. Phần loại phải rút khỏi nhóm cũ, phần thêm vào nhóm mới. Nếu cả hai dùng channel mới, net currency vẫn có thể đúng nhưng phân bổ còn dư/thiếu 100000 như e1.
5. Không. Loại đối tượng, bộ lọc và vòng đời có thể giải thích vắng log; active không lưu mọi phiên bản nên không thể tạo lại rồi gọi là chứng cứ gốc. Ghi thiếu và giới hạn kết luận.
6. Không. Giao diện đúng và authorization đúng là hai cổng khác nhau; lịch sử có thể nhạy cảm hơn current. Cần bằng chứng phạm vi xem/chia sẻ riêng, không tự mở quyền.
7. Chỉ logic fixture đã được kiểm. Còn metadata/release/config thật, completeness nguồn cùng cut, runtime/đích, quyền, đọc đồng thời, retention và hiệu năng; PASS bộ nhớ không xác nhận các lớp đó.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ xác định câu hỏi về lần nhận/current/delta trước khi chọn vùng, không dùng một count chung cho ba lớp.
- [ ] Object, loại aDSO, release/revision và Write Change Log được ghi theo evidence; chưa có thì ghi CHƯA XÁC MINH.
- [ ] Scope và cut giữ source/client/company/year/ledger, filter, giới hạn preview và phạm vi người xem.
- [ ] K đủ bảy phần và giữ chuỗi/số không đầu; load/package/record và activation/package/record có vai trò riêng.
- [ ] Bridge L1→A1/L2→A2 được ghi là dữ kiện lab; năm vector S0–S4 khớp mục 5.4.
- [ ] S4 đủ 7 current/8 ever K, d vắng và f/h zero còn; mọi K/currency/amount/channel khớp E4.
- [ ] Inbound 0/current 7/log 11 tại S4 được giải thích riêng, không cộng active với after-image hoặc ledger như một tập current.
- [ ] G1/G2 khớp từng ảnh, tọa độ và thuộc tính cũ/mới; e1 loại STORE, e2 loại số âm thành +20000, e7 zero vẫn có mặt.
- [ ] Bốn nhóm cuối đúng count/sum; 165000 VND và 6500 USD-cent tách riêng; C0 cộng net cửa sổ 15000/1500 khớp S4.
- [ ] Thiếu G1, scope S4A-only, mất zero hoặc sai bù trừ có phán quyết và bằng chứng lệch cụ thể, không sửa expected theo candidate.
- [ ] FULL thiếu partition không suy delete; rollback Standard đã activation chỉ xét cấu hình Write Change Log/phụ thuộc, không áp sang Data Mart.
- [ ] Kết luận tách PASS_ARTIFACT_ONLY khỏi SAP chưa xác minh; không truy vấn bảng vật lý, thay quyền/retention, tải, activation hoặc publish thật.

## 11. Kết luận: vùng đúng, cut đúng, câu hỏi đúng

Đọc vùng dữ liệu không phải tìm một bảng rồi SUM. Phải bắt đầu từ cấu hình aDSO và câu hỏi nghiệp vụ, giữ danh tính request tách K, so đúng cut và cửa sổ log, sau đó đối chiếu từng payload lẫn nhóm tiền tệ.

Trong REGION-LAB-v1, S4 có 7 current K nhưng 11 contribution trong cửa sổ và 7 dòng nhận qua hai load. VND 165000 và USD 6500 cent chỉ có ý nghĩa khi đi cùng snapshot, namespace và cầu nối được công bố. Bằng chứng đó giúp phân biệt một vùng trống hợp lý với thiếu dữ liệu, một log nhiều ảnh hợp lý với trùng nghiệp vụ, và một tổng đúng với trạng thái thật sự đúng trong phạm vi bài.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu SAP chính thức đã được đối chiếu để xác định ranh giới khái niệm. Trang SAP Learning có thể được cập nhật; khi áp dụng ở một hệ cụ thể phải kiểm release, tùy chọn và quyền thực tế. Không nguồn nào xác nhận REGION-LAB-v1 là dữ liệu hay kết quả SAP.

1. [SAP Learning — Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): vai trò các vùng Standard, semantic/technical keys và quy tắc cập nhật.
2. [SAP Learning — Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): cấu trúc vùng/view và ý nghĩa phụ thuộc modeling properties.
3. [SAP Learning — Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): ví dụ cập nhật cùng K và ảnh trước/sau khi activation.
4. [SAP Learning — Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): load/activation requests, khác biệt compression và các phụ thuộc quản trị.
5. [SAP Learning — Maintaining DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/maintaining-datastore-objects-advanced_b8aa7009-e9a2-4b12-a9de-f45875524fb5): phân biệt mô hình hóa, quản lý và chức năng display.
6. [SAP Learning — Use Different Types of DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-different-types-of-datastore-objects-advanced_b1e85c00-78c4-482a-b199-d8a5fd350803): biến thể Staging, Data Mart và Direct Update; không áp một cách đọc cho mọi loại.
7. [SAP Help — Standard DataStore Object, BW/4HANA 2023](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html): điều kiện Snapshot Support, đầy đủ FULL và quan hệ Write Change Log/rollback. Nội dung được xác minh qua bản trích chỉ mục; không khẳng định đã mở được trang đầy đủ khi Help trả trang không có văn bản đọc được.

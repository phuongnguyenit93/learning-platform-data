# Kiểm tra thay đổi mới, cập nhật và xóa được nguồn biểu diễn

> **Trọng tâm bài học:** kiểm chứng cách một nguồn SAP biểu diễn thay đổi và cách consumer biến các bản tin đó thành trạng thái báo cáo đúng. **Nguyên tắc cốt lõi:** dấu của số tiền không quyết định thao tác dữ liệu; phải đọc hợp đồng khóa, bản ảnh và xóa của đúng tuyến, rồi đối chiếu từng dòng trước khi chấp nhận tổng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thay đổi nghiệp vụ tại nguồn, biểu diễn trong luồng trích xuất, thao tác ở đích và ảnh hưởng lên báo cáo.
2. Xác định điều kiện để diễn giải after-image, upsert, delete chỉ có khóa và dữ liệu không thay đổi tổng tiền.
3. Tính trạng thái sau initial và delta từ bộ chứng từ có dòng âm, trạng thái thay đổi, thuộc tính đổi nhóm và dòng số không.
4. Thiết kế phép thử phát hiện mất xóa, cộng nhầm after-image, phát lại và bản cũ tới muộn.
5. Lập hồ sơ kiểm chứng có quan sát, ngoại lệ, retest và giới hạn kết luận theo nguồn–giao diện–consumer thực tế.

## 1. Không kiểm tra delta bằng cách đếm ba chữ I, U, D

Một dự án có thể nhìn thấy các mã thao tác nhưng vẫn trả báo cáo sai. Ví dụ, số tiền mới của một dòng là 95 EUR không có nghĩa phải cộng thêm 95 EUR. Một dòng -120 EUR có thể là chứng từ điều chỉnh hợp lệ, không phải lệnh xóa một dòng +120 EUR. Một thay đổi nhóm khách hàng không đổi tiền nhưng làm báo cáo theo nhóm khác đi.

Đề bài cần giải quyết là: **nguồn biểu diễn điều gì, consumer có hiểu đúng biểu diễn ấy và kết quả được công bố có tái hiện được trạng thái nghiệp vụ hay không?** Không phải bắt mọi connector phải phát cùng tên cột hoặc cùng số sự kiện.

Bài sử dụng nguồn và chứng từ **giả lập độc lập**. Các thao tác sửa/xóa phía dưới xảy ra trên quan hệ dữ liệu thử `EDU_DOC_STATE`, không phải hướng dẫn sửa hoặc xóa trực tiếp bút toán SAP đã hạch toán. Chứng từ điều chỉnh âm được đưa vào fixture như một dòng nghiệp vụ riêng. Khi áp dụng thật, dùng quy trình nghiệp vụ và môi trường kiểm thử đã được phê duyệt.

### 1.1. Bốn tầng phải nhìn riêng

| Tầng | Câu hỏi cần trả lời | Bằng chứng cần giữ |
| --- | --- | --- |
| Nghiệp vụ/ứng dụng nguồn | Tạo đối tượng mới, sửa thuộc tính, đổi trạng thái, ghi điều chỉnh hay lưu trữ? | Khóa, trạng thái trước/sau và hành động được phép |
| Giao diện trích xuất | Gửi bản ảnh hiện tại, chênh lệch cộng dồn, before/after hay tín hiệu xóa? | Tuyến, metadata, payload và ngữ nghĩa chính thức |
| Đích dữ liệu | Lưu log thay đổi hay lưu hiện trạng theo khóa? | Mapping, quy tắc áp dụng và biên đã hoàn tất |
| Báo cáo/tiêu thụ | Dòng nào thuộc phạm vi và nhóm nào nhận số tiền? | Bộ lọc, quyền, snapshot, tập khóa và measure |

Một thuật ngữ có thể mang nghĩa khác ở các tầng. “Reverse image” của một delta process BW là khái niệm cập nhật kỹ thuật; không đồng nhất với một hóa đơn điều chỉnh có số tiền âm. “Deleted” trong bảng theo dõi delta cũng không tự chứng minh doanh nghiệp đã hủy giao dịch.

### 1.2. Khả năng thực sự cần kiểm chứng

Trước khi viết bộ thử, chốt mục đích của sản phẩm dữ liệu:

- **Hiện trạng:** cần đúng giá trị mới nhất ở biên C; không nhất thiết nhận mọi trạng thái trung gian.
- **Lịch sử thay đổi:** cần giữ cả các lần thay đổi được yêu cầu và thứ tự có thẩm quyền; một after-image cuối không đáp ứng thay thế.
- **Phát sinh kế toán/nghiệp vụ:** giữ các dòng phát sinh theo quy tắc của nguồn, bao gồm số âm hợp lệ; không áp cách xóa trạng thái tùy ý.
- **Tổng công bố tại một thời điểm:** còn cần phiên dữ liệu, quyền và quy tắc bất biến của bản đã phát hành.

Nếu nguồn gộp hai lần sửa 80→90→95 thành bản ảnh 95, điều đó có thể đủ cho hiện trạng. Nó chưa chứng minh lịch sử 90 có thể tái tạo. Không đánh FAIL một tuyến hiện trạng chỉ vì không có sự kiện cho mọi thao tác UI; cũng không nhận tuyến đó là lịch sử kiểm toán đầy đủ.

## 2. Đọc hợp đồng biểu diễn trước khi thử dữ liệu

### 2.1. Những câu phải có đáp án

Một phiếu tiền kiểm cần ghi rõ:

```text
RepresentationContract: CHANGE-REP-V1
Purpose: trạng thái hiện tại của quan hệ dữ liệu thử
Source: edition/release + object + khả năng trích xuất đã xác minh
Route: giao diện và connection type thực tế
Consumer: sản phẩm, kiểu đích, chế độ tải và mapping version
BusinessKey: SourceSystem, Client, Ledger, CompanyCode,
             FiscalYear, Document, Item
PayloadKind: full after-image theo khóa, hoặc REMOVE theo khóa
OrderEvidence: căn cứ thứ tự/phiên bản được tuyến bảo đảm
Scope: công ty 1000, dữ liệu thử đã được phép đọc
ReportRule: Status = POSTED, tổng SignedAmount theo Currency
Checkpoint: biên hoàn tất ở đích, không chỉ giờ job bắt đầu
Publication: chỉ sau kiểm tra khóa, field, dấu, nhóm và ngoại lệ
```

Các tên `PayloadKind`, `REMOVE`, `Revision` trong bài là **lớp chuẩn hóa học tập**. Chúng không phải tên cột, mã operation hay API SAP dùng chung. Hồ sơ thật phải ghi cách ánh xạ từ metadata chính thức và payload đã quan sát của đúng tuyến sang hợp đồng cần kiểm chứng.

### 2.2. Ba kiểu biểu diễn thường bị trộn

**Bản ảnh sau thay đổi:** bản tin mang trạng thái mới của khóa. Nếu R02 từ 80 thành 95, đích hiện trạng phải thành 95, không thành 175. Cần xác định những cột nào đầy đủ, cột nào không được cung cấp và `null` có nghĩa gì.

Trong hợp đồng fixture này, `PRESENT` là **full image**, không phải bản vá chỉ gồm field vừa sửa. Vì vậy thiếu `Currency` là lỗi payload; không có nghĩa là giữ currency cũ hoặc tự lấy EUR từ dòng bên cạnh. Ngược lại, một field được cung cấp với giá trị `null` phải được xét theo tính bắt buộc và ngữ nghĩa của chính field đó. Nếu tuyến thật gửi partial image thì phải có contract và quy tắc ghép riêng được xác minh, không tái sử dụng máy móc quy tắc thay toàn bộ của fixture.

**Chênh lệch cộng dồn:** luồng được định nghĩa là đóng góp tăng/giảm. Chênh của phép sửa 80→95 là +15. Muốn cộng dồn phải có ngữ nghĩa và cơ chế không áp cùng đóng góp hai lần. Không tự đổi after-image thành delta cộng bằng cách nhìn dấu.

**Before/after hoặc tín hiệu xóa:** cần hiểu cặp bản ảnh, record mode và mô hình cập nhật. Không lấy riêng một thành phần của cặp làm phát sinh mới. Xóa chỉ mang khóa không cung cấp amount để người đọc cộng trừ tùy ý.

Không xây dựng “bộ dịch vạn năng” chỉ dựa trên một chữ. Với [remote subscription UPSERT trong BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/a9f926ea021d49da826bdb68537cf6c8.html), SAP mô tả đường hiện trạng và ánh xạ delete/after-image riêng. Với [subscription INSERT](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/6219dc9683684ad6804a59ae118b3a79.html), mô hình và ngữ nghĩa record mode khác. Đó là hai ví dụ **có phạm vi sản phẩm**, không phải quy tắc áp mọi source của Datasphere.

### 2.3. Nguồn có thể không phân biệt insert và update như ta muốn

Trong [định dạng đích Kafka của Datasphere replication flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/6df55db4028842c1b1866e709ffef456.html), tài liệu phân biệt hành vi theo source: ABAP/S/4HANA có thể cung cấp upsert thay vì tách insert/update. Tài liệu cũng mô tả delete chỉ có khóa và việc trường thứ tự không được điền cho mọi source.

Hệ quả thiết kế cho bài này: không dùng việc đích “đã có khóa” để tuyên bố đó là nghiệp vụ sửa. Khóa có thể mới với đích vì initial chưa đầy đủ hoặc phạm vi tải vừa mở rộng. Ngược lại, bản tin upsert có thể lặp khóa nhưng chỉ đổi nhóm, không đổi tiền. Cần so với trạng thái nguồn và biên baseline có thẩm quyền.

### 2.4. Khả năng xóa không được suy từ một cờ CDC

Đối với CDS, kiểm tra annotation và điều kiện của đúng cơ chế extraction. [Analytics Annotations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/44ec04bc8de24103b400d261fde99462/c2dd92fb83784c4a87e16e66abeeacbd.html?locale=en-US&state=PRODUCTION&version=2023.latest) mô tả riêng các cơ chế by-element và CDC. [Tài liệu loading/replication CDS](https://help.sap.com/docs/SAP_LANDSCAPE_TRANSFORMATION_REPLICATION_SERVER_FOR_SAP_S4HANA/6c1517d53535498181a2c12d31d1b54a/369eff37c3144f5b894d84d8dc7ff645.html) đặt yêu cầu mapping khóa cho đường CDC được mô tả.

Không từ đó kết luận mọi CDS có delta sẽ phát cùng delete, theo dõi mọi bảng join hoặc phù hợp mọi consumer. Phiếu kiểm chứng phải có một ca xóa được ứng dụng/nguồn cho phép, payload thực tế và kết quả đích. Nếu xóa không được hỗ trợ, ghi giới hạn và phương án đáp ứng yêu cầu; không tự sinh tombstone từ một lần preview vắng dòng.

## 3. Thiết kế phép thử có oracle và biên rõ ràng

### 3.1. Chuỗi kiểm chứng

```mermaid
flowchart TD
    A["Chốt nguồn - tuyến - đích"] --> B["Chốt khóa và loại bản ảnh"]
    B --> C["Giữ snapshot S0 và oracle"]
    C --> D["Chạy initial tới biên C0"]
    D --> E["Tạo thay đổi trong fixture được phép"]
    E --> F["Giữ payload và metadata gốc"]
    F --> G["Áp dụng theo semantics đã xác minh"]
    G --> H["Đối chiếu khóa và field tại C1"]
    H --> I["Đối chiếu nhóm - dấu - tổng"]
    I --> J{"Còn lỗi hoặc thiếu bằng chứng?"}
    J -- Có --> K["Chặn ký - lưu lỗi - retest"]
    J -- Không --> L["Kết luận có phạm vi và biên"]
```

Oracle là kết quả kỳ vọng tính độc lập từ fixture, không phải bản sao output mà pipeline vừa trả. Bằng chứng thật còn cần phân biệt snapshot nguồn với ảnh chụp preview bị giới hạn số dòng.

### 3.2. Một phép thử không chỉ có amount

Với từng ca, ghi:

- Khóa trước/sau, có hoặc không tồn tại và đủ cột khóa.
- Amount, currency, status, group, liên kết điều chỉnh nếu có.
- Biên nguồn và biên đích đã quan sát; lỗi hoặc phần chưa bắt kịp.
- Số dòng vật lý so với số khóa phân biệt trong **hiện trạng**.
- Tập khóa thiếu/thừa, so field từng khóa và nhóm.
- Tổng dương, tổng âm, số dòng bằng 0 và tổng ròng theo currency.
- Phạm vi quyền của người kiểm thử và đầu ra được phép chia sẻ.

Count sự kiện của log không phải count dòng hiện trạng. Một delete có thể để lại bản ghi kỹ thuật trong khu vực delta nhưng không còn là dòng active cho báo cáo. [Delta Capture của local table Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/154bdffb35814d5481d1f6de143a6b9e.html) phân biệt hai đường tiêu thụ này và lưu ý thay đổi phụ thuộc app/source. Không truy cập cấu trúc nội bộ như API ổn định để tự xử lý thay cho ứng dụng hỗ trợ.

### 3.3. Khóa, thứ tự và bằng chứng không được bịa

Fixture dưới có `Revision` tăng trong từng khóa và `EventID` để giải thích replay. Trong hệ thống thật, chỉ dùng căn cứ thứ tự mà tuyến thực sự bảo đảm. Giờ tới đích hay thời gian ghi log của máy nhận không tự chứng minh thay đổi nào mới hơn.

Nếu tuyến không cung cấp version/event ID như fixture, không tự thêm chúng bằng thời điểm máy nhận rồi nhận rằng đã bảo đảm đúng thứ tự. Xác định cơ chế resume/commit/khử trùng của sản phẩm và cách kiểm chứng ở biên; nếu còn khoảng trống bằng chứng thì ghi HOLD.

## 4. Ví dụ hoàn chỉnh: từ tám dòng ban đầu tới chín dòng hiện trạng

### 4.1. Phạm vi và dữ liệu S0

`EDU_DOC_STATE` là quan hệ thử có khóa đầy đủ theo hợp đồng. Để bảng đọc ngắn, mọi dòng có `SourceSystem=EDU1`, `Client=100`, `Ledger=0L`, `CompanyCode=1000`, `FiscalYear=2027`, `Currency=EUR`, `Item=001`; `Rxx` chỉ là nhãn trình bày cho khóa, không thay thế khóa khi triển khai.

Measure `SignedAmount` biểu diễn giá trị có dấu của tập thử. Báo cáo `REP_POSTED_V1` chỉ lấy `Status=POSTED`; thu nhận raw giữ cả POSTED và PARKED. `GroupCode` là thuộc tính phân tích của dòng; không thuộc khóa. Không có quy đổi tiền tệ trong fixture.

| Nhãn | Document | Revision S0 | SignedAmount EUR | Status | GroupCode | Ý nghĩa học tập |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | 900001 | 1 | 120 | POSTED | R | Dòng dương sẽ có dòng điều chỉnh riêng |
| R02 | 900002 | 1 | 80 | POSTED | R | Sẽ được sửa số tiền trong quan hệ thử |
| R03 | 900003 | 1 | -20 | POSTED | R | Dòng âm hợp lệ, sẽ đổi nhóm |
| R04 | 900004 | 1 | 50 | POSTED | W | Dòng thử cho xóa vật lý được phép |
| R05 | 900005 | 1 | 30 | PARKED | W | Raw có, báo cáo chưa lấy |
| R06 | 900006 | 1 | 0 | POSTED | R | Dòng 0 vẫn cần bảo toàn khóa |
| R07 | 900007 | 1 | 40 | POSTED | W | Cặp triệt tiêu với R08 |
| R08 | 900008 | 1 | -40 | POSTED | W | Cặp triệt tiêu với R07 |

Oracle S0:

```text
Raw: 8 dòng, 8 khóa; dương 320, âm -60, 0 có 1 dòng; net 260 EUR.
Report POSTED: 7 dòng, 7 khóa; dương 290, âm -60; net 230 EUR.
Report theo nhóm: R = 180; W = 50 EUR.
Khóa ngoài report nhưng trong raw: R05.
```

Số 260 không phải kết quả mong đợi của report POSTED. Hai tầng cùng hợp lệ nhưng khác phạm vi. Nếu người xem chỉ có quyền một tập nhỏ hơn, phải lập oracle quyền riêng thay vì đưa cả raw vào báo cáo cho đủ tổng.

### 4.2. Bảy thay đổi có ý nghĩa và ba lượt kiểm tra lặp/cũ

Chạy initial S0 tới C0, sau đó xử lý các thay đổi có hiệu lực tới C1. Lớp chuẩn hóa dùng `PRESENT` cho **full after-image**, `REMOVE` cho xóa theo khóa. Trường không được đề cập ở bảng giữ như S0; bản tin PRESENT thực tế của fixture phải có đủ cột theo hợp đồng.

| ID | Khóa | Revision mới | Biểu diễn logic | Dữ kiện sau thay đổi hoặc lý do |
| --- | --- | --- | --- | --- |
| E01 | R02 | 2 | PRESENT | Amount 95, POSTED, R |
| E02 | R09: Document 900009 | 1 | PRESENT | Amount -120, POSTED, R; `ReversesDocument=900001` |
| E03 | R04 | 2 | REMOVE | Chỉ đủ khóa; amount/status/group không có trong payload |
| E04 | R05 | 2 | PRESENT | Amount 30, POSTED, W |
| E05 | R03 | 2 | PRESENT | Amount -20, POSTED, S |
| E06 | R10: Document 900010 | 1 | PRESENT | Amount 60, POSTED, W |
| E09 | R07 | 2 | PRESENT | Amount 40, POSTED, S |
| E07 | R02 | 2 | Phát lại E01 | Cùng EventID/payload được nhận thêm một lần |
| E08 | R02 | 1 | Bản cũ tới muộn | Amount 80, POSTED, R; không mới hơn revision 2 |
| E10 | R04 | 1 | Bản cũ sau xóa | Amount 50, POSTED, W; không được làm R04 sống lại |

E09 được đặt trước các lượt lặp/cũ trong thứ tự thực hiện bảng. ID là nhãn, không yêu cầu sắp thứ tự bằng chuỗi E01/E02. Căn cứ mới/cũ trong fixture là revision từng khóa và metadata đã chốt, không phải `ORDER BY EventID`.

R09 và R10 kế thừa các trường chung, có Item 001 và Currency EUR. R09 là **khóa mới với số âm**, không phải REMOVE R01. `ReversesDocument` là quan hệ nghiệp vụ dùng giải thích, không phải lệnh kỹ thuật xóa.

### 4.3. Trạng thái S1 phải nhận được

| Khóa active tại C1 | Revision | Amount EUR | Status | Group |
| --- | --- | --- | --- | --- |
| R01 | 1 | 120 | POSTED | R |
| R02 | 2 | 95 | POSTED | R |
| R03 | 2 | -20 | POSTED | S |
| R05 | 2 | 30 | POSTED | W |
| R06 | 1 | 0 | POSTED | R |
| R07 | 2 | 40 | POSTED | S |
| R08 | 1 | -40 | POSTED | W |
| R09 | 1 | -120 | POSTED | R |
| R10 | 1 | 60 | POSTED | W |

R04 không còn active. Nếu mô hình giữ marker/version của R04 phục vụ chống áp bản cũ thì marker đó không phải một chứng từ báo cáo mới. Việc giữ trạng thái kỹ thuật và vòng đời marker phải theo cơ chế được sản phẩm hỗ trợ, không tự sửa bảng hệ thống SAP.

```text
Khóa S1 = {R01,R02,R03,R05,R06,R07,R08,R09,R10}
9 dòng active = 9 khóa phân biệt.
Dương = 120 + 95 + 30 + 40 + 60 = 345 EUR.
Âm    = -20 - 40 - 120          = -180 EUR.
Net   = 345 - 180              = 165 EUR.
Dòng số 0: R06, count = 1.
Nhóm R = 120 + 95 + 0 - 120 = 95 EUR.
Nhóm S = -20 + 40           = 20 EUR.
Nhóm W = 30 - 40 + 60       = 50 EUR.
```

Tất cả dòng S1 đều POSTED, nên raw active và report cùng 165. Đó là kết quả của fixture, không phải quy tắc hai tầng luôn bằng nhau.

Cầu nối raw: `260 + 15 - 120 - 50 + 60 = 165`. Đổi status và group không đổi raw amount.

Cầu nối report: `230 + 15 - 120 - 50 + 30 + 60 = 165`. R05 đi vào report thêm 30 dù tiền tại raw không đổi. E05/E09 làm đổi nhóm, không đổi net. E07/E08/E10 không được tạo đóng góp mới.

### 4.4. Các quyết định thiết kế và lý do

1. **Giữ raw rộng hơn filter trạng thái của báo cáo.** R05 đã có baseline trước khi POSTED, giúp đối chiếu chuyển phạm vi; vẫn giới hạn raw trong quyền thu nhận được duyệt. Không chọn giải pháp thu mọi dữ liệu trái quyền.
2. **Dùng khóa đầy đủ và không ghép group/status vào khóa.** E05/E09 thay nhóm của cùng dòng; nếu đưa group vào khóa rồi chỉ insert sẽ để lại nhóm cũ và nhân tiền.
3. **Lưu hiện trạng riêng với bằng chứng thay đổi.** Có thể giữ log cho điều tra, nhưng report không SUM cả initial và mọi bản ảnh. Một bảng log 14 bản ghi không tự sai; sai khi gọi nó là chín dòng hiện trạng.
4. **Kiểm tra cả khóa/field và dương/âm.** Hai cặp triệt tiêu tạo tổng đẹp dù mất thông tin. Dòng 0 không làm tổng lệch nhưng vẫn thuộc tập cần bảo toàn.
5. **Chặn công bố khi không xác định mới/cũ hoặc payload sai hợp đồng.** Không lấy timestamp đến đích chữa thiếu metadata nguồn. Kết quả cũ được giữ theo chính sách, có nhãn độ mới; không tự gọi nó là S1.

### 4.5. Hồ sơ nghiệm thu đầu-cuối đã điền

Hồ sơ logic `CHANGE-REP-V1/C1` gồm contract mục 2, S0, bảng E01–E10, S1, cầu nối và ma trận dưới. Đây là **quan sát giả lập** để người học biết cách kết luận; chưa phải bằng chứng đã chạy một tenant SAP.

| Cổng | Điều kiện và thao tác | Quan sát giả lập | Quyết định và điều kiện đi tiếp |
| --- | --- | --- | --- |
| G1 | Khảo sát đúng nguồn/tuyến/consumer/mode | Có fixture, chưa có định danh release và payload runtime thật | PASS chuẩn bị dữ liệu; NOT_TESTED hỗ trợ/runtime thật |
| G2 | Initial tới C0, đối chiếu S0 | Raw 8 khóa/260; POSTED 7/230; R05 chưa vào report | PASS baseline fixture |
| G3 | Áp bảy thay đổi có nghĩa tới C1 | Đúng 9 khóa, từng field S1, 345/-180/165 | PASS áp dụng hiện trạng |
| G4 | Kiểm tra loại nghiệp vụ và nhóm | R01/R09 cùng tồn tại; R03 ở S, R07 ở S; nhóm 95/20/50 | PASS dấu/nhóm; không suy từ net đơn lẻ |
| G5 | Phát E07/E08/E10 sau C1 | Vẫn 9 dòng/9 khóa active; R02 revision 2/amount 95, R04 không active, R03/R07 ở S; 345/-180/165, zero 1 và nhóm 95/20/50 | PASS replay/cũ trong giả định revision fixture; không suy exactly-once cho mọi sự cố |
| G6 | Ca độc lập bỏ xử lý REMOVE | Có R04=50, thành 10 khóa/215 | FAIL mapping xóa; không bù -50 vào tổng |
| G6-R | Sửa mapping trong bộ thử, phục hồi từ biên được kiểm soát và áp lại | Đúng 9 khóa/165, R04 vắng; E10 không hồi sinh R04 | PASS retest fixture; giữ cả quan sát G6 lỗi |
| G7 | Ca độc lập PRESENT R10 thiếu Currency | Cổng schema/đơn vị chặn ứng viên; không ký một tổng đầy đủ | PASS xử lý ngoại lệ nếu đúng hành vi; vẫn chưa có bản S1 hợp lệ từ ca lỗi |
| G7-R | Nối G7: xác minh Currency của R10 từ nguồn được phép, sửa mapping/payload ở tầng gây lỗi rồi chạy lại từ S0 tới cùng C1 bằng cơ chế được duyệt | R10=60 EUR, POSTED, W; đủ chín khóa S1, dương 345/âm -180, zero 1, nhóm R95/S20/W50; phát lại không đổi field hoặc count | PASS retest fixture sau sửa; giữ payload/quan sát G7 lỗi và bằng chứng sửa, không điền EUR tay ở báo cáo để qua cổng |

**Nhánh ngoại lệ:** nếu E03 thiếu một thành phần khóa, không đoán khóa từ amount 50 hoặc xóa mọi dòng trùng Document. Giữ payload lỗi trong nơi được phép, báo BLOCKED cho biên C1 và sửa tại tầng có thẩm quyền; không tiếp tục công bố 165 chỉ vì đã biết đáp án.

Người phát triển ký mapping đã thử; người phụ trách nguồn xác nhận ngữ nghĩa và phép thử thay đổi được phép; người kiểm thử xác nhận expected/actual; chủ báo cáo chấp nhận phạm vi và giới hạn. Vai trò này là phân công học tập, không phải role SAP chuẩn. Chỉ sau khi thay quan sát giả lập bằng bằng chứng thật và đạt các cổng tương ứng mới cân nhắc ký triển khai đúng phạm vi đó.

**Phiếu kết luận mẫu:** `CHANGE-REP-V1/C1` đạt phép tính và hành vi fixture sau G6-R/G7-R, cho sản phẩm **hiện trạng** cùng phạm vi công ty 1000 và chín khóa đã liệt kê. Chưa ký hỗ trợ của tuyến thật, metadata/thứ tự thực, lịch sử mọi lần sửa, quyền runtime hoặc phục hồi ở mọi dạng gián đoạn. Các phần đó ghi `NOT_TESTED` cho tới khi có actual và người xác nhận tương ứng; không dùng net 165 để lấp khoảng trống bằng chứng. Ca lỗi và retest độc lập phải nối đúng baseline/version, không cộng chúng thành các thay đổi nghiệp vụ bổ sung.

## 5. Thực hiện trên tuyến SAP mà không đồng nhất các sản phẩm

### 5.1. Đối chiếu record mode theo đúng tuyến

Với ODP/BW, ghi delta process, record mode, mô hình đích và quy tắc cập nhật đã được tài liệu hóa. [Tài liệu ODP OData](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/5876a040e7d94530b71db4597f9f61a0.html?locale=en-US) nhấn mạnh vai trò của delta process/record mode. Không coi tất cả row nhận qua OData là bản ảnh có thể append.

Với Datasphere replication flow, trước hết kiểm tra [ma trận source–target–load type](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html). Có Initial and Delta trong sản phẩm không có nghĩa mọi tổ hợp nguồn và đích cùng hỗ trợ. Sau đó mới xác minh object và phép thử ở môi trường cụ thể.

[Run settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html) phân biệt các load type. Delta Only không thay thế baseline đầy đủ. Nếu R01 không thay đổi sau khi bắt đầu nhận delta, việc chưa thấy R01 không phải bằng chứng nó đã bị xóa. Không ghép một full không nhất quán và một delta độc lập rồi nhận rằng không có khoảng trống.

### 5.2. Không giả định mỗi xóa đều có before-image đầy đủ

Kiểm tra payload thực tế ở điểm giao tiếp được hỗ trợ. Nếu xóa chỉ có khóa, các điều kiện trên Status/Group/Amount có thể không đánh giá được như khi đọc một bản ảnh đầy đủ. Một bước `WHERE Status='POSTED'` áp vào mọi payload sẽ có nguy cơ loại E03 vì Status vắng, giữ sai R04.

Thiết kế mẫu là thu nhận các thay đổi thuộc phạm vi được duyệt vào lớp hiện trạng theo hợp đồng, sau đó áp filter báo cáo. Nếu cần filter sớm, phải chứng minh semantics của connector cho cả rời/vào phạm vi và delete, không tự viết lại hành vi của engine bằng suy đoán. Thử riêng R05 PARKED→POSTED và POSTED→PARKED.

Không suy “không xuất hiện trong lô delta” là xóa. Với full snapshot, chỉ được suy chênh tập khóa sau khi có bằng chứng snapshot đầy đủ, đúng phạm vi, cùng quyền và biên nhất quán. Với lô delta, sự im lặng thường chỉ là không có bản tin trong phần đã nhận.

### 5.3. Dữ liệu chủ, text và quan hệ join cũng là thay đổi

Nếu một nhãn hoặc thuộc tính đến từ nguồn phụ, thay đổi ở nguồn đó có được truyền tới các dòng đang tồn tại không? Bài dùng GroupCode ngay trên dòng để tập trung phép tính; thực tế cần biết nó là dữ liệu lưu tại fact, thuộc tính hiện tại của master hay giá trị tại ngày hiệu lực.

Ca thử phải giữ nguyên khóa/amount của fact rồi đổi một thuộc tính được phép ở nguồn phụ. Đích chỉ đạt khi hành vi phù hợp hợp đồng lịch sử/hiện trạng; không mặc định mọi join CDS hoặc mọi flow tự theo dõi mọi bảng. Đổi text không sinh thêm amount, nhưng join nhiều ngôn ngữ có thể nhân dòng nếu mapping sai.

### 5.4. Phục hồi cần kiểm chứng trạng thái, không xóa log cho sạch

Mã giả sau chỉ mô tả bộ thử độc lập, không phải script chạy SAP, không thay thế cơ chế transaction/commit của sản phẩm:

```text
Với payload thuộc Generation G1 đã xác minh:
  kiểm tra đủ khóa và loại biểu diễn
  nếu PRESENT: kiểm tra đầy đủ field theo hợp đồng, amount-currency hợp lệ
  xác định revision có thẩm quyền của chính khóa đó
  nếu revision cũ hơn: không thay trạng thái, giữ bằng chứng theo chính sách
  nếu cùng revision và cùng nội dung: không áp lại đóng góp
  nếu cùng revision mà khác nội dung: chặn, ghi xung đột cần xử lý
  nếu mới hơn và PRESENT: thay trạng thái theo khóa
  nếu mới hơn và REMOVE: bỏ khóa khỏi active, giữ khả năng chặn bản cũ
  chỉ công nhận biên hoàn tất sau khi dữ liệu và trạng thái xử lý nhất quán
  đối chiếu oracle tại biên trước khi công bố
```

Không dùng mã giả nếu tuyến không cung cấp revision như fixture. Với cơ chế hỗ trợ tự quản lý thứ tự và checkpoint, kiểm thử cơ chế đó qua output và dấu vết được phép. Khi không biết bản ảnh đã commit hay chưa, báo trạng thái chưa chắc chắn và dùng thủ tục resume/retry được duyệt; không reset hàng đợi, đổi subscriber hay xóa đích để ép job xanh.

## 6. Ma trận ca kiểm thử độc lập

Mỗi ca bắt đầu từ S0 hoặc S1 được ghi trong bảng. Không cộng các sai lệch ở nhiều ca thành một “tổng lỗi”. Expected là oracle; actual chỉ được điền sau quan sát thật hoặc ghi rõ giả lập.

| Ca | Điểm bắt đầu và thay đổi | Kết quả kỳ vọng / dấu hiệu bắt lỗi |
| --- | --- | --- |
| T01 | Initial S0 | Raw 8 khóa/260; report 7 khóa/230; giữ R06=0 |
| T02 | S0, chỉ E01 | R02=95; raw 275, report 245; không có R02 thứ hai |
| T03 | S0, chỉ E02 | 9 khóa raw/140; report 8 khóa/110; R01 và R09 cùng tồn tại |
| T04 | S0, chỉ E03 | 7 khóa raw/210; report 6 khóa/180; payload thiếu amount không phải lỗi riêng của REMOVE |
| T05 | S0, chỉ E04 | Raw vẫn 8/260; report thành 8/260; R05 đi vào phạm vi |
| T06 | S0, chỉ E05 | Raw 260/report 230; R tăng từ 180 lên 200, S=-20, W=50; tổng không đổi |
| T07 | S0, chỉ E09 | Report R180/W10/S40; 230 không đổi, R07 đổi nhóm |
| T08 | S0, bảy thay đổi có nghĩa | S1 9 khóa/165; dương 345, âm -180; nhóm R95/S20/W50 |
| T09 | S1, E07/E08/E10 | Giữ S1; đặc biệt R02=95, R04 không active |
| T10 | S0, append sáu PRESENT, bỏ REMOVE | Lỗi: 14 dòng vật lý, 10 khóa phân biệt, 345 EUR; không gọi đây là hiện trạng |
| T11 | Sau T10, append lại E01 | Lỗi tăng thành 440 EUR; thêm 95 không có nghiệp vụ mới |
| T12 | S1 nhưng R04 chưa bị loại | Lỗi: 10 khóa/215; thiếu xử lý xóa |
| T13 | S1 nhưng R01 bị xóa do thấy R09 âm | Lỗi: 8 khóa/45; mất dòng gốc của quan hệ điều chỉnh |
| T14 | S1, bỏ cả R07/R08 khi export | Lỗi: 7 khóa, net vẫn 165; dương 305, âm -140, nhóm S=-20/W90 |
| T15 | S1, R05 revision 3 chuyển lại PARKED | Raw 9 khóa/165; report 8 khóa/135; không để bản POSTED cũ còn active |
| T16 | S1, R06 bị bỏ vì amount=0 | Lỗi: 8 khóa, net 165; thiếu khóa và count zero |
| T17 | S1, R02 cùng revision 2 có amount 96 thay vì 95 | Xung đột; không tự chọn bản tới sau và ký C1 |
| T18 | S1, thêm R11=25 EUR, POSTED, W; ngày nghiệp vụ cũ nhưng commit mới | Nếu thuộc phạm vi contract: 10 khóa/190; không bỏ vì lọc chỉ ngày nghiệp vụ mới |

Ở T06, bỏ -20 khỏi R làm R **tăng** 180→200, S nhận -20. Đây là lý do cần tính lại đóng góp có dấu thay vì suy từ số dòng chuyển đi. Khi chạy bộ thử, ghi đúng biến động +20/-20; không mô tả số âm như số dương.

T03/T04 là ca riêng nên không cộng kết quả 140 và 210 để suy S1. T10 cố tình tính cả R05 PARKED trong raw, không so 345 với một report chỉ POSTED. Mọi mã tiền đều EUR trong fixture; dữ liệu thêm currency khác phải tách tổng hoặc có hợp đồng quy đổi khác.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả thấy được | Cách sửa và kiểm tra lại |
| --- | --- | --- |
| Dùng dấu âm làm mã xóa | R09 làm mất R01; còn 45 thay vì 165 | Phân biệt type kỹ thuật với SignedAmount; giữ hai khóa điều chỉnh |
| Cộng after-image 95 lên 80 | R02 thành 175, S1 thành 245 | Xác minh semantics; hiện trạng thay theo khóa, thử T02/T08 |
| Chỉ giữ positive amount | Mất -180 tiền hợp lệ | Giữ dấu nguồn; đối chiếu dương/âm và khóa |
| Đưa GroupCode vào khóa hiện trạng | Đổi nhóm sinh thêm dòng cũ | Khóa theo hạt ổn định; kiểm R03/R07 chỉ có một bản active |
| Filter status trên delete chỉ có khóa | E03 bị rơi, S1 thành 215 | Dùng tuyến/filter được hỗ trợ cho delete; retest missing non-key fields |
| Coi im lặng trong delta là xóa | Xóa nhầm các khóa không thay đổi | Chỉ áp xóa có căn cứ; kiểm R01/R06 không đổi vẫn tồn tại |
| Chỉ so net 165 | Thiếu R07/R08 hoặc R06 vẫn qua | So khóa, field, count theo dấu và zero |
| Dùng giờ đến làm thứ tự nguồn | E08 ghi đè 95 về 80 | Kiểm cơ chế thứ tự chính thức; chặn khi không đủ căn cứ |
| Quên trạng thái đã xóa khi replay | E10 hồi sinh R04 | Kiểm phục hồi/bản cũ sau xóa theo cơ chế hỗ trợ |
| Đồng nhất log và active | Initial/after-image cùng bị SUM | Tách vai trò lưu trữ/tiêu thụ và kiểm bảng được query |
| Dùng null=0 cho mọi payload | Che thiếu amount/currency | Validate theo loại bản tin; PRESENT khác REMOVE |
| Thấy chữ CDC rồi cam kết lịch sử đầy đủ | Các lần sửa trung gian không tái tạo được | Chốt hiện trạng hay lịch sử; bổ sung ca 80→90→95 |
| Xóa log/checkpoint để làm job xanh | Không còn chứng minh continuity | Giữ dấu vết, dùng phục hồi được duyệt, đối chiếu lại biên |
| Ghi PASS runtime từ phép tính fixture | Người nhận tưởng tuyến SAP đã được chạy | Tách expected, mô phỏng, actual và NOT_TESTED rõ ràng |

## Bài thực hành

Các bài độc lập, dùng đầy đủ contract và dữ liệu ở mục 4. Không tạo giao dịch thật. Hãy tự tính trước khi mở đáp án.

### Bài 1 — Lập bảng hiện trạng

Từ S0, áp bảy thay đổi có nghĩa rồi E07/E08/E10. Liệt kê khóa active, số tiền R02, trạng thái R05, nhóm R03/R07, dương/âm/zero và tổng theo nhóm. Giải thích vì sao raw và report bằng nhau ở S1 nhưng không bằng nhau ở S0.

### Bài 2 — Không có mã Insert riêng

Một tuyến chỉ đưa nhãn upsert cho cả E01 và E02. Cần gì để biết R02 đang thay trạng thái của một khóa còn R09 là dòng nghiệp vụ mới trong fixture? Có được kết luận mọi khóa chưa thấy ở đích đều là nghiệp vụ mới không? Viết bốn loại bằng chứng cần giữ khi ánh xạ tuyến thật.

### Bài 3 — Các lỗi không được cộng lẫn

Ca A bắt đầu S0 và append sáu PRESENT E01/E02/E04/E05/E06/E09, bỏ E03. Ca B bắt đầu từ kết quả sai A và append lại E01. Ca C độc lập có S1 đúng mọi thứ trừ R04 vẫn active. Tính net/count phù hợp và đề xuất retest, không thêm dòng tiền bù.

### Bài 4 — Tổng đẹp nhưng mất dữ liệu

Một export S1 bỏ R07/R08; export khác chỉ bỏ R06. Tính net, count và số kiểm soát phân biệt hai lỗi. Đề xuất một tiêu chí Given–When–Then không chỉ kiểm net.

### Bài 5 — Rời phạm vi và xóa chỉ có khóa

Bắt đầu S1, R05 revision 3 chuyển lại PARKED, amount 30 không đổi. Sau đó, trong cùng ca, quan hệ dữ liệu thử cho phép REMOVE R05 revision 4 chỉ có khóa. Hãy tính raw/report sau mỗi bước. Vì sao filter status áp mù lên payload xóa không đủ? Phải phân biệt quyền nào với filter nào?

### Bài 6 — Payload không đủ để ký

Ba ca độc lập: A có R02 revision 2 amount 96 mâu thuẫn bản 95 đã biết; B có PRESENT R10 thiếu Currency; C bắt đầu S0 và nhận E03 REMOVE R04 đủ khóa nhưng thiếu amount/status/group như hợp đồng. Ca nào cần chặn, ca nào có thể xử lý? Nếu đầu ra hiện tại vẫn hiện 165 thì có được ký không?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** Active R01/R02/R03/R05/R06/R07/R08/R09/R10; 9 khóa. R02=95, R05 POSTED, R03 và R07 ở S. Dương 345, âm -180, zero 1, net 165 EUR. R95/S20/W50. S0 loại R05 khỏi report nên raw 260 khác report 230; S1 mọi dòng active đều POSTED. R04 không sống lại khi nhận E10.

**Bài 2.** So khóa với baseline S0 có thẩm quyền và trạng thái nguồn tại biên, không dựa vào tên opcode đơn lẻ. Trong fixture R02 có từ S0, R09 chưa có và có quan hệ điều chỉnh tới R01. Một khóa mới với đích có thể là phần initial bị thiếu hoặc mới vào phạm vi, nên chưa đủ kết luận nghiệp vụ mới. Bốn nhóm bằng chứng: nguồn/release/object và chế độ; metadata/payload gốc; khóa cùng baseline/biên/quyền; mapping và quan sát trạng thái đích. Nếu mục tiêu chỉ hiện trạng, upsert vẫn có thể đáp ứng dù không gắn nhãn tạo/sửa nghiệp vụ riêng.

**Bài 3.** A: `260+95-120+30-20+60+40=345`, 14 dòng vật lý/10 khóa phân biệt vì có hai khóa mới và không xóa. B: 440, 15 dòng/10 khóa sau thêm 95. C: 215, 10 khóa. Sửa áp dụng hiện trạng/xóa và phục hồi theo biên được phép, retest phải đúng 9 khóa/165, R02=95, R04 vắng, replay không đổi. Không gộp chênh của A/B/C thành một lỗi chung hoặc bù tay.

**Bài 4.** Bỏ R07/R08: 7 khóa/net 165; dương 305, âm -140, zero 1; nhóm S=-20/W90. Bỏ R06: 8 khóa/net 165; dương 345, âm -180, zero 0. GWT: Given S1 có chín khóa theo contract và bản export cùng quyền/biên, When đọc toàn phạm vi, Then tập thiếu/thừa rỗng, amount/group mỗi khóa đúng và zero count 1; thiếu cặp hoặc dòng 0 phải FAIL dù net 165.

**Bài 5.** Sau đổi PARKED: raw 9/165; report 8/135. Sau REMOVE R05: raw 8/135; report vẫn 8/135 vì R05 đã ngoài report. Payload xóa không có Status để lọc như full image, nhưng vẫn phải loại R05 khỏi raw current. Cần chứng minh ngữ nghĩa filter của tuyến; quyền thu nhận raw và quyền người xem báo cáo được phê duyệt riêng, không dùng một status filter làm kiểm soát quyền.

**Bài 6.** A xung đột cùng revision: chặn, giữ bằng chứng và giải quyết bằng nguồn/cơ chế có thẩm quyền. B thiếu đơn vị bắt buộc của PRESENT: chặn ứng viên, không tự gán EUR chỉ vì các dòng khác EUR. C hợp lệ theo hợp đồng REMOVE key-only, có thể loại R04 khỏi active nếu đúng biên/thứ tự. Một net 165 không chứng minh A/B đã được xử lý; không ký bản mới khi cổng còn lỗi. Nếu giữ bản công bố cũ thì phải nói rõ biên và độ mới, không gọi đó là kết quả C1 mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao upsert không đồng nghĩa một giao dịch nghiệp vụ mới hoặc sửa?
2. After-image 95 và chênh lệch +15 khác nhau như thế nào khi trạng thái cũ là 80?
3. Tại sao một delete có thể không có amount mà vẫn là bản tin hợp lệ?
4. Một dòng -120 tham chiếu dòng +120 có làm hai khóa biến mất không?
5. Cùng tổng và cùng count có đủ chứng minh mọi field đúng không?
6. Có thể lấy giờ nhận ở đích làm version nguồn khi connector không có Seq không?
7. Khi nguồn chỉ cung cấp trạng thái cuối, có được cam kết đủ lịch sử từng lần sửa không?
8. Kết quả kiểm fixture khác bằng chứng runtime ở điểm nào?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Upsert mô tả cách áp dụng theo khóa trong một giao diện; ngữ cảnh nghiệp vụ và baseline có thể khác. Cần nguồn, khóa, biên và yêu cầu sản phẩm dữ liệu.
2. After-image thay 80 bằng 95; +15 chỉ cộng khi luồng được định nghĩa là delta cộng dồn với xử lý lặp phù hợp. Trộn hai loại tạo 175 hoặc thiếu tiền.
3. Hợp đồng có thể biểu diễn xóa chỉ bằng khóa. Consumer loại đúng khóa hiện trạng thay vì đòi amount; payload thiếu khóa thì vẫn phải chặn.
4. Không trong fixture. Đó là hai dòng nghiệp vụ, net 0 nhưng phải giữ cả hai và liên kết. Không suy thao tác kỹ thuật từ dấu tiền.
5. Không. Đổi group giữa hai dòng hoặc bù amount có thể giữ count/net; cần so field theo khóa và nhóm ở đúng biên.
6. Không. Độ trễ mạng/retry có thể đảo thứ tự nhận. Dùng căn cứ của tuyến hoặc ghi không đủ bằng chứng, không tự tạo bảo đảm.
7. Không. Chốt phạm vi hiện trạng hoặc tìm đường lịch sử đáp ứng yêu cầu; không bịa trạng thái trung gian đã không lưu.
8. Fixture chứng minh phép tính và quy tắc dự kiến. Runtime còn phải có route/release, quyền, payload, biên commit, lỗi/phục hồi và quan sát thật của chính môi trường.

</details>

## Checklist nghiệm thu biểu diễn thay đổi

- [ ] Đã ghi đúng edition/release, object, giao diện, consumer và chế độ tải.
- [ ] Đã chốt hiện trạng, lịch sử hay phát sinh nghiệp vụ là sản phẩm cần nhận.
- [ ] Có metadata và payload thực tế để xác minh loại bản ảnh; không chỉ dựa tên opcode.
- [ ] Khóa đầy đủ, giữ mã có số 0 đầu và không đưa thuộc tính biến động vào khóa tùy ý.
- [ ] Baseline initial và biên thay đổi nối tiếp có bằng chứng, không suy từ giờ job.
- [ ] Có ca tạo mới, sửa amount, sửa thuộc tính không đổi amount và sửa trạng thái.
- [ ] Có ca xóa được nguồn hỗ trợ, bao gồm thiếu non-key fields khi hợp đồng cho phép.
- [ ] Dòng âm/điều chỉnh và xóa kỹ thuật được kiểm thử khác nhau.
- [ ] Kiểm field theo khóa, tổng nhóm, dương/âm, zero và net theo currency.
- [ ] Đã thử rời/vào phạm vi filter và giới hạn quyền ở các tầng thích hợp.
- [ ] Đã thử replay, bản cũ sau cập nhật và bản cũ sau xóa bằng cơ chế được hỗ trợ.
- [ ] Null/missing và schema lỗi được xử lý theo loại payload, không lấp 0 để ký.
- [ ] Log/Delta Capture và active state không bị trộn thành một measure báo cáo.
- [ ] Phục hồi giữ dấu vết và có retest tại biên, không xóa mù checkpoint hay bù số nguồn.
- [ ] Expected, mô phỏng, actual, BLOCKED và NOT_TESTED được ghi tách biệt.
- [ ] Kết luận và người ký chỉ bao phủ những tuyến, ca, quyền và biên đã có bằng chứng.

## Tài liệu tham khảo

Các nguồn SAP dưới đây hỗ trợ các điểm sản phẩm có phạm vi riêng. Chọn đúng release/connection/target trước khi áp dụng. Fixture, mã chuẩn hóa, số tiền, ma trận ca và quyết định nghiệm thu trong bài là thiết kế học tập độc lập, không phải payload hoặc kết quả chạy SAP có sẵn.

1. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): ma trận kết nối và load type.
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): Initial, Delta và giới hạn suy tính đầy đủ khi bỏ baseline.
3. [SAP Help — Apache Kafka Targets for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/6df55db4028842c1b1866e709ffef456.html): ví dụ cụ thể về mã thao tác, upsert ABAP, key-only delete và giới hạn Seq. Không áp định dạng Kafka cho mọi đích.
4. [SAP Help — Capturing Delta Changes in Your Local Table](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/154bdffb35814d5481d1f6de143a6b9e.html): phân biệt Delta Capture và active records, hành vi thay đổi phụ thuộc app/source.
5. [SAP Help — Remote Subscription of Type UPSERT](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/a9f926ea021d49da826bdb68537cf6c8.html): ví dụ hiện trạng và ánh xạ after-image/delete trong BW/4HANA.
6. [SAP Help — Remote Subscription of Type INSERT](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/6219dc9683684ad6804a59ae118b3a79.html): ví dụ delta process và bản ảnh trong tuyến được mô tả.
7. [SAP Help — Analytics Annotations, SAP S/4HANA on-premise 2023](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/44ec04bc8de24103b400d261fde99462/c2dd92fb83784c4a87e16e66abeeacbd.html?locale=en-US&state=PRODUCTION&version=2023.latest): các nhóm annotation extraction/by-element/CDC.
8. [SAP Help — Loading and Replicating Data from ABAP CDS Views](https://help.sap.com/docs/SAP_LANDSCAPE_TRANSFORMATION_REPLICATION_SERVER_FOR_SAP_S4HANA/6c1517d53535498181a2c12d31d1b54a/369eff37c3144f5b894d84d8dc7ff645.html): mapping khóa cho cơ chế CDC trong phạm vi tài liệu.
9. [SAP Help — Using the OData Service to Extract ODP Data](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/5876a040e7d94530b71db4597f9f61a0.html?locale=en-US): ngữ nghĩa delta process và record mode, không phải hướng dẫn bỏ qua giới hạn hỗ trợ của tuyến.

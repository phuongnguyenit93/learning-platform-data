# Theo dõi khởi tạo delta và hàng đợi khi dùng ODP

> **Trọng tâm bài học:** nối bằng chứng khởi tạo, subscription, request và dữ liệu ở đích để biết một luồng ODP đã đi đến đâu. **Nguyên tắc cốt lõi:** hàng đợi có dữ liệu, request đã truyền và báo cáo đã đúng là ba kết luận khác nhau; chỉ xác nhận bắt kịp khi đúng subscriber, đúng biên và đúng tập chứng từ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định đúng hệ nguồn, provider/context, queue, subscriber và subscription trước khi đọc trạng thái delta.
2. Phân biệt bằng chứng khởi tạo thành công với một lần đọc full hoặc một job có trạng thái tốt.
3. Đọc chuỗi request và unit trong ODQMON, rồi nối với run và dữ liệu của consumer.
4. Tính số kiểm soát cho cập nhật, dòng âm, xóa thử nghiệm và phát lại mà không cộng bản ảnh như giao dịch mới.
5. Phát hiện nguy cơ tồn đọng, mất khả năng đọc lại hoặc lệch phiên; lập hồ sơ xử lý có giới hạn và quyền rõ ràng.

## 1. Hàng đợi đang nói về điều gì?

Một bảng SAP có thêm chứng từ, một request ODQ xuất hiện và một dashboard thay đổi số không phải cùng một sự kiện. Giữa chúng có cơ chế lấy thay đổi của provider, subscription của consumer, truyền dữ liệu, cập nhật trạng thái đích và bước công bố cho người dùng. Người theo dõi delta phải tìm được đoạn nào đã có bằng chứng, đoạn nào mới là giả định.

Ví dụ, báo cáo vẫn là 300 EUR trong khi nguồn đã là 320 EUR. Có thể provider chưa đưa thay đổi tới đường ODP; có thể subscriber chưa yêu cầu phần mới; có thể truyền thất bại; cũng có thể dữ liệu đã tới staging nhưng chưa cập nhật bảng được báo cáo đọc. Chạy lại báo cáo nhiều lần không phân biệt được các nguyên nhân đó.

Bài này khảo sát một tuyến ODP được hỗ trợ và đã được xác định trước, chẳng hạn ODP DataSource từ hệ ABAP tới SAP BW/4HANA, hoặc tuyến ODP SAPI từ on-premise tới SAP Datasphere theo hướng dẫn tương ứng. Không coi việc một connector tự nhận có CDC là bằng chứng nó được phép dùng ODP-RFC. Không dùng ODQMON để hợp thức hóa một tuyến nằm ngoài phạm vi hỗ trợ.

Tất cả mã queue, run, request, nhãn batch và dữ liệu dưới đây là **mô phỏng học tập**. Không có thao tác trên SAP thật; không có hướng dẫn thay đổi trực tiếp bảng hàng đợi, ép xác nhận request hoặc xóa subscription để làm sạch màn hình. Người triển khai phải thay nhãn giả lập bằng định danh có thật và đối chiếu đúng tài liệu edition/release.

### 1.1. Năm kết luận cần tách riêng

| Kết luận | Bằng chứng tối thiểu cần tìm | Điều chưa được suy ra |
| --- | --- | --- |
| Tuyến tích hợp được hỗ trợ | Nguồn, release, object/interface, consumer và mode khớp tài liệu | Mọi object cùng hệ đều hỗ trợ delta |
| Khởi tạo đúng subscription | Request khởi tạo và kết quả consumer, phạm vi, đường nối tới delta | Một lần full thành công tự tạo continuity |
| Phần thay đổi đã có trên đường ODP | Quan sát phù hợp loại provider, request/unit và biên liên quan | Mọi provider đều đẩy dòng ngay sau commit |
| Consumer đã xử lý | Run/object và bằng chứng cập nhật ở đích | Request truyền xong nghĩa là báo cáo đã đúng |
| Báo cáo bắt kịp | Cùng biên, tập khóa/giá trị, quyền và phiên công bố | Một tổng đúng đủ chứng minh không mất dòng |

Một kết luận bàn giao tốt có thể là: “Subscription B đã khởi tạo đúng; lần truyền B1 chưa hoàn tất theo trạng thái quan sát, đích công bố vẫn ở T0; chưa chứng nhận báo cáo bắt kịp T3.” Câu này có ích hơn “ODP đang lỗi” vì nêu được phần đúng, phần thiếu và biên kiểm tra tiếp.

## 2. Bản đồ từ queue tới báo cáo

### 2.1. Những danh tính không được trộn

SAP mô tả ODQMON qua các góc nhìn queue, subscription, request và unit. Queue là điểm theo dõi dữ liệu của provider; subscriber là bên tiêu thụ; subscription gắn việc nhận dữ liệu với consumer cụ thể. Request biểu diễn lần yêu cầu truyền, còn unit là đơn vị dữ liệu trong quá trình đó. Phải ghi đủ tổ hợp thay vì chỉ chụp tên DataSource. Xem [Monitoring Delta Queues](https://help.sap.com/docs/ABAP_PLATFORM_NEW/f1afe2b5ff9d4b5d82d2c58051ffefc5/7b5bce89037f4897a69b02ecda028517.html?locale=en-US).

| Cấp nhận diện | Ví dụ logic trong bài | Vì sao cần giữ |
| --- | --- | --- |
| Hệ nguồn và client | EDU-S4-QA, client thử nghiệm 100 | Hai client có thể có cùng tên nguồn nhưng dữ liệu khác |
| Provider/context và object | ODP SAPI, ZEDU_SIGNED_DOC | Không đồng nhất SAPI, CDS và SQL service |
| Queue | Q_DOC trong bảng theo dõi học tập | Không lấy queue gần giống thay cho queue thực |
| Subscriber type và subscriber | A: consumer BW; B: consumer Datasphere | Hai bên có thể chậm nhanh khác nhau |
| Subscription | SUB_A_V1, SUB_B_V1 | Run mới không mặc định tiếp tục subscription cũ |
| Request nguồn | ID lấy từ monitor của hệ thật | Nối lần truyền với biên và trạng thái |
| Run/object ở consumer | BW DTP/request hoặc Datasphere flow/object | Một flow chứa nhiều object có thể có tình trạng khác nhau |
| Đích và phiên công bố | CURRENT_DOC, PUB_T0/PUB_T3 | Staging nhận dữ liệu khác báo cáo đã được công bố |

`Q_DOC`, `SUB_A_V1` hay `PUB_T3` không phải tên trường hay cú pháp cấu hình SAP. Đó là nhãn nối bằng chứng. Khi ghi hồ sơ thật, lưu cả technical ID và nhãn người dùng đọc được, có thời điểm quan sát, múi giờ và môi trường.

### 2.2. Sơ đồ đường kiểm chứng

```mermaid
flowchart TD
    A["Chứng từ trong phạm vi được duyệt"] --> B["Provider và cơ chế delta đã xác minh"]
    B --> C["Queue đúng hệ nguồn và client"]
    C --> D["Subscription A"]
    C --> E["Subscription B"]
    D --> F["Request và unit của A"]
    E --> G["Request và unit của B"]
    F --> H["Run và cập nhật đích A"]
    G --> I["Run và cập nhật đích B"]
    H --> J["Đối chiếu cùng biên và đúng quyền"]
    I --> J
    J --> K{"Đủ khóa, giá trị và continuity?"}
    K -->|Có| L["Công bố kết luận có phạm vi"]
    K -->|Chưa| M["Giữ phiên cũ và hồ sơ ngoại lệ"]
```

Không suy từ nhánh A sang nhánh B. A có thể đã nhận hết trong khi B còn request chưa xác nhận. Ngược lại, B chạy tốt không chứng minh subscription A còn dùng đúng phạm vi hoặc tiếp tục được sau gián đoạn.

### 2.3. PUSH và PULL ảnh hưởng cách đọc hàng đợi

Hướng dẫn SAP cho ODP SAPI tới Datasphere phân biệt extractor đẩy dữ liệu vào ODQ với extractor lấy dữ liệu theo yêu cầu. Vì vậy, “có thay đổi nghiệp vụ nhưng chưa thấy unit mới” chưa đủ để kết luận mất delta. Trước hết phải biết provider thuộc cách nào, đã có request phù hợp hay chưa và điều kiện thực thi nào còn thiếu. Xem [Replication Flow for ODP SAPI Datasources](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518621673.html).

Bài chỉ dùng các batch logic B1–B3 để chia phép tính. **Một batch học tập không phải một ODQ unit, một gói mạng hay một request SAP bắt buộc.** Một consumer có thể nhận nhiều batch qua một request; một request cũng có thể chia thành nhiều unit. So count ở cùng loại đối tượng và cùng biên, không so trực tiếp “ba sự kiện” với “ba dòng ở mọi màn hình”.

## 3. Đọc khởi tạo và chuỗi request có căn cứ

### 3.1. Hồ sơ khởi tạo cần trả lời sáu câu

1. **Khởi tạo ai?** Đúng subscriber và subscription dự kiến hay một phiên thử trước đó?
2. **Khởi tạo cái gì?** Đúng object, bộ lọc, khóa, vai trò tiền và phạm vi tổ chức chưa?
3. **Khởi tạo theo cơ chế nào?** Có dữ liệu ban đầu hay một phương án không có dữ liệu đã được phê duyệt?
4. **Biên nối với thay đổi ở đâu?** Là định danh/biên do cơ chế nguồn hỗ trợ, không phải tự lấy giờ job kết thúc làm token delta.
5. **Đích đã nhận và áp dụng thế nào?** Đúng số dòng, khóa, amount và cách xử lý bản ảnh chưa?
6. **Ai được phép xem?** Dữ liệu thu nhận và dữ liệu công bố có thể có phạm vi khác nhau nhưng phải theo thiết kế quyền.

Trong bối cảnh BW/4HANA được SAP Learning mô tả, lần thực thi Delta DTP đầu tiên có thể thực hiện khởi tạo; phương án khởi tạo không dữ liệu cần có cơ sở về lịch sử ở đích. Không biến ghi chú ấy thành quy tắc cho mọi loại consumer. Một bài kiểm chứng phải lưu mode thực tế và kết quả, không chỉ tên job. Xem [Implementing Delta Loads with ODP_SAP](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap).

Ví dụ sai: bảng đích đang rỗng, nhóm chọn “không dữ liệu” để chạy nhanh, sau đó chỉ thấy các thay đổi mới. Việc delta mới chạy được không chứng minh tám dòng lịch sử T0 từng tồn tại ở đích. Kết luận đúng là chưa đạt yêu cầu lịch sử; cần phương án khởi tạo/nạp nền có kiểm soát phù hợp consumer và nguồn.

### 3.2. Thứ tự đọc trong monitor

Bắt đầu ở đúng nguồn và client, dùng bộ lọc xác định trong hồ sơ, rồi đi sâu từ queue xuống subscription, request và unit khi cần. Trong mỗi ảnh/log, ghi thời điểm lấy bằng chứng. Nếu hai ảnh cách nhau vài phút, nguồn đang thay đổi có thể làm count khác nhau mà không có lỗi.

| Bước đọc | Ghi lại | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Queue | Provider/object, queue, thời điểm, phạm vi quan sát | Đang xem đúng nguồn hay chỉ queue trùng tên? |
| Subscription | Subscriber type, subscriber, subscription và tình trạng | Đây có phải bên đang phục vụ báo cáo? |
| Khởi tạo | Loại request, selection, kết quả consumer tương ứng | Đã có nền dữ liệu đúng và đường nối delta chưa? |
| Request gần nhất | Technical ID, trạng thái, mốc/biên, lỗi và số liệu có nghĩa theo màn hình | Có request mới, đang chạy hay chưa kết thúc? |
| Unit khi cần | Quan hệ với request, biên, số liệu chi tiết được phép đọc | Dữ liệu nào đã sẵn sàng cho lần truyền đang xét? |
| Consumer | Flow/object hoặc DTP, run ID, cập nhật target, error log | Dữ liệu đến được lớp nào và được áp dụng chưa? |
| Báo cáo | Model/query, snapshot, người thử, filter và khóa | Báo cáo đang dùng phiên nào? |

Không bắt đầu bằng nút quản trị có thể thay đổi trạng thái. Chế độ xem, quyền đọc log và phạm vi payload phải được duyệt. Hạn chế tải toàn bộ dữ liệu chỉ để kiểm tra một request; ưu tiên metadata rồi chọn ít khóa chẩn đoán cần thiết trong phạm vi quyền.

### 3.3. TSN, thời gian và lần delta không có dòng

Trong tài liệu chi tiết ODQMON, TSN liên quan trình tự giao dịch của queue; ID giao dịch không được suy là cùng thứ tự commit. Tài liệu cũng minh họa lần delta không có dòng mà các giới hạn TSN không dịch theo giờ job. Vì vậy, không biến timestamp hiển thị thành watermark nghiệp vụ tự chế. Xem [Details of ODQMON](https://help.sap.com/docs/SUPPORT_CONTENT/bwdabc/3361382411.html).

Áp dụng vào kiểm chứng:

- Lưu định danh và biên kỹ thuật nguyên trạng, kèm cách đọc theo tài liệu đúng phiên bản.
- Giờ job chạy, ngày ghi sổ và biên queue là các trường khác nhau.
- Một lần 0 dòng chỉ chứng minh kết quả của lần yêu cầu trong ngữ cảnh ấy; chưa tự chứng minh provider không có thay đổi liên quan.
- Nếu thay đổi nghiệp vụ đã được xác nhận nhưng không tới đích, lần theo provider, điều kiện chọn, request và consumer; không tự sửa biên hay bỏ qua request cũ.
- Nếu hệ thật chỉ cung cấp một phần metadata, ghi “chưa có bằng chứng” thay vì điền số giả.

### 3.4. Trạng thái truyền không thay thế trạng thái nghiệp vụ

Đối với request chưa kết thúc hoặc lỗi, SAP có hướng dẫn xem request và log trích xuất, gồm ngữ cảnh log ODQ/Extraction trong tài liệu tương ứng. Bài chỉ dùng chúng để phân loại, không yêu cầu thực hiện các chức năng đóng request. Xem [Monitoring Requests in the Delta Queue Monitor](https://help.sap.com/saphelp_gbt10/helpdata/en/72/eb60cd5e984b29a079b58b47d5b178/content.htm?no_cache=true).

Ví dụ chẩn đoán có căn cứ:

- “Có lỗi trích xuất ở request nguồn X” là khác “đích áp dụng sai after-image”.
- “Request của B chưa xác nhận theo quan sát” là khác “bảng đích B chắc chắn chưa ghi gì”. Phải kiểm tra riêng dữ liệu và transaction/run ở B.
- “Request nguồn đã xác nhận” cũng không tự chứng nhận model phân tích chọn đúng measure, quyền hoặc phiên.

Nếu trình tự xác nhận và commit khác nhau theo consumer, ghi rõ hợp đồng tích hợp đó. Không dựa trên một sơ đồ tổng quát để khẳng định hai hệ có transaction phân tán nguyên tử.

## 4. Ví dụ hoàn chỉnh: hai subscriber, một queue, hai mức bắt kịp

### 4.1. Hợp đồng và bộ dữ liệu T0

Dự án học tập `ODQ-WATCH-V1` theo dõi giá trị có dấu của các dòng tài liệu thử nghiệm. Hệ nguồn giả lập là `EDU-S4-QA`, object `ZEDU_SIGNED_DOC`; khi thực hiện thật phải thay bằng object đã kiểm chứng được hỗ trợ. Giả định riêng của fixture: provider có thể biểu diễn các thao tác dưới đây và lớp chuẩn hóa được duyệt đã ánh xạ chính xác thành bản ảnh hiện trạng hoặc thao tác xóa khóa. Đây không phải cấu trúc payload ODP chuẩn.

Hai consumer A và B cùng cần hiện trạng đầy đủ T0 và các thay đổi tiếp theo. A minh họa nhóm vận hành BW/4HANA, B minh họa nhóm vận hành Datasphere. Họ có subscription riêng, có thể nhận theo nhịp khác nhau; không chia sẻ nhãn batch như một token kỹ thuật chung.

```text
Contract: ODQ-WATCH-V1
Scope: công ty 1000 và 2000, EUR, tập tài liệu thử nghiệm
Grain: một dòng tài liệu có dấu
BusinessKey: SourceSystem + Client + CompanyCode + FiscalYear
             + DocumentNumber + ItemNumber
TargetShape: CURRENT, tối đa một dòng hiện hành trên mỗi BusinessKey
Baseline: T0, 8 khóa, 300.00 EUR
Source snapshots: T0, T1, T2, T3 bất biến trong bộ thử
A subscription: SUB_A_V1
B subscription: SUB_B_V1
Publication: chỉ công bố phiên đã đối chiếu; candidate lỗi không thay phiên trước
Freshness policy của bài: 300 giây cho thay đổi chưa có ở phiên công bố
Units: amount dùng EUR, thời gian quan sát dưới đây dùng UTC
```

Mỗi K là bí danh của khóa đầy đủ trong cột “phần khóa phân biệt”. Các giá trị chung: SourceSystem=`EDU-S4-QA`, Client=`100`, FiscalYear=`2027`, ItemNumber=`001`. Số tài liệu được lưu dạng chuỗi, không bỏ số 0 đầu.

| Bí danh | CompanyCode | DocumentNumber | Nhóm giải thích | Amount EUR ở T0 |
| --- | --- | --- | --- | ---: |
| K01 | 1000 | 0000001001 | R | 120.00 |
| K02 | 1000 | 0000001002 | R | 80.00 |
| K03 | 1000 | 0000001003 | R | -20.00 |
| K04 | 1000 | 0000001004 | W | 40.00 |
| K05 | 1000 | 0000001005 | W | 25.00 |
| K06 | 1000 | 0000001006 | W | -25.00 |
| K07 | 2000 | 0000002001 | R | 50.00 |
| K08 | 2000 | 0000002002 | W | 30.00 |

Số kiểm soát T0:

```text
8 dòng vật lý = 8 khóa phân biệt
Dương = 120 + 80 + 40 + 25 + 50 + 30 = 345.00 EUR
Âm    = -20 - 25 = -45.00 EUR
Thuần = 300.00 EUR
Công ty 1000 = 220.00; công ty 2000 = 80.00
Nhóm R = 230.00; nhóm W = 70.00
```

K05 và K06 triệt tiêu tổng nhưng là hai dòng hợp lệ. Không được bỏ chúng chỉ vì số thuần không thay đổi.

### 4.2. Chuỗi thay đổi sau khi khởi tạo

Trong fixture, cả A và B đã hoàn tất khởi tạo tương ứng trước 09:06 UTC và đã đối chiếu T0. Bảng dưới không mô tả thay đổi phát sinh giữa hai lần khởi tạo; nó tách vấn đề theo dõi hàng đợi khỏi bài toán chọn biên nạp đầu.

| Batch logic | Giờ commit nguồn UTC | Sự kiện và khóa | Ngữ nghĩa chuẩn hóa riêng của bộ thử | Ảnh hưởng thuần |
| --- | --- | --- | --- | ---: |
| B1 | 09:06 | E01, K02 | UPDATE: thay 80.00 bằng 95.00; nhóm R giữ nguyên | +15.00 |
| B1 | 09:06 | E02, K09 | INSERT: -10.00, công ty 1000, tài liệu 0000001009, nhóm R, tham chiếu K01 | -10.00 |
| B1 | 09:06 | E03, K04 | DELETE thử nghiệm theo khóa; K04 không còn ở hiện trạng | -40.00 |
| B2 | 09:10 | E04, K07 | UPDATE: thay 50.00 bằng 70.00; nhóm R giữ nguyên | +20.00 |
| B2 | 09:10 | E05, K10 | INSERT: +35.00, công ty 1000, tài liệu 0000001010, nhóm W | +35.00 |
| B3 | 09:15 | E06, K11 | INSERT: +12.00, công ty 2000, tài liệu 0000002011, nhóm W | +12.00 |
| B3 | 09:15 | E07, K12 | INSERT: -12.00, công ty 2000, tài liệu 0000002012, nhóm W | -12.00 |

Các dòng mới dùng các thành phần khóa chung đã nêu. E01–E07 là mã sự kiện để đối chiếu mô phỏng; không phải khẳng định ODP có trường EventId này trên mọi tuyến.

**Phân biệt hai loại âm/xóa:** K09 là dòng điều chỉnh âm, K01 vẫn tồn tại 120 EUR. E03 là xóa một bản ghi của nguồn thử nghiệm, không phải bút toán đảo. Không thực hành xóa bút toán SAP đã hạch toán để tạo ca thử. Chọn môi trường/đối tượng test được phép và semantics nguồn thật tương ứng; nếu nguồn không hỗ trợ physical delete, đánh dấu nhánh ấy ngoài khả năng, không tự tạo tombstone.

Các trạng thái cuối kỳ vọng:

| Biên | Khóa hiện hành | Dòng/khóa | Dương EUR | Âm EUR | Thuần EUR | Công ty 1000/2000 | Nhóm R/W |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| T0 | K01–K08 | 8 | 345.00 | -45.00 | 300.00 | 220.00 / 80.00 | 230.00 / 70.00 |
| T1, sau B1 | K01,K02,K03,K05,K06,K07,K08,K09 | 8 | 320.00 | -55.00 | 265.00 | 185.00 / 80.00 | 235.00 / 30.00 |
| T2, sau B2 | T1 thêm K10; K07=70.00 | 9 | 375.00 | -55.00 | 320.00 | 220.00 / 100.00 | 255.00 / 65.00 |
| T3, sau B3 | T2 thêm K11,K12 | 11 | 387.00 | -67.00 | 320.00 | 220.00 / 100.00 | 255.00 / 65.00 |

Phép tính theo thay đổi là cầu nối giải thích, không phải cách cộng payload bất kỳ:

```text
T1 = 300 + (95 - 80) - 10 - 40 = 265.00 EUR
T2 = 265 + (70 - 50) + 35       = 320.00 EUR
T3 = 320 + 12 - 12             = 320.00 EUR
```

T1 và T0 cùng tám khóa nhưng khác thành phần và giá trị; T2 và T3 cùng số thuần nhưng khác hai khóa. Cả hai là bẫy cho việc chỉ nhìn một chỉ tiêu monitor.

### 4.3. Quan sát lúc 09:17 UTC

Quan sát sau được giả lập để luyện cách kết luận. Khi chạy thật phải lấy metadata và bằng chứng thật, không chép sẵn các kết quả này.

| Lớp | Consumer A | Consumer B |
| --- | --- | --- |
| Khởi tạo | SUB_A_V1 đã đối chiếu T0 | SUB_B_V1 đã đối chiếu T0 |
| Nguồn và đường thay đổi | Bộ thử xác nhận B1–B3 theo nguồn đã chọn | Cùng bộ thử, nhưng theo dõi request của B riêng |
| Request/subscription | Chuỗi của A đã xử lý tới phần tương ứng T3 | Có request liên quan B1; monitor quan sát chưa xác nhận; có lỗi consumer cần điều tra |
| Đích ứng viên | Đã kiểm T3 | Lần ứng viên lỗi được xác nhận không công bố; chưa dùng staging làm hiện trạng |
| Phiên đang công bố | PUB_A_T3, 11 khóa, 320.00 EUR | PUB_B_T0, 8 khóa, 300.00 EUR |
| Kết luận | PASS đối chiếu fixture T3 cho A | Chưa bắt kịp T3; giữ cảnh báo và phiên cũ |

Ở B, hai điều “request chưa xác nhận” và “phiên công bố còn T0” là **hai quan sát độc lập**. Không suy rollback từ cờ chưa xác nhận. Trước khi phục hồi, người vận hành vẫn phải xác minh request/run nào đã ghi staging, đích ứng viên có gì và cơ chế tiếp tục sẽ xử lý lại ra sao.

Theo chính sách 300 giây của bài, thay đổi chưa xuất hiện ở phiên công bố cũ nhất là B1 lúc 09:06. Tại 09:17:

```text
Tuổi thay đổi tồn đọng cũ nhất đã biết = 11 phút = 660 giây > 300
```

Không tính 09:17 trừ 09:15 rồi kết luận B chỉ chậm hai phút. Cách đó chỉ nhìn thay đổi mới nhất, bỏ qua B1 đang chờ. Cũng không gọi “09:17 trừ lần mở dashboard” là độ trễ nguồn–đích.

Nếu không có giờ commit đáng tin hoặc không quan sát được phần tồn đọng, báo độ trễ ấy là **chưa đo được**, kèm chỉ báo thay thế và giới hạn. Không tự gán timestamp queue thành ngày nghiệp vụ.

### 4.4. Chọn kiểm soát vì lý do gì?

1. **Hai subscription được theo dõi riêng.** A bắt kịp không làm B được miễn điều tra, và A không được bị dừng/xóa chỉ để sửa nhánh B.
2. **Đích là hiện trạng theo khóa.** E01/E04 thay giá trị cũ; nếu cộng nguyên after-image, báo cáo sai dù mọi dòng đã được truyền.
3. **Có cặp triệt tiêu và kiểm tra theo khóa.** K05/K06 hoặc K11/K12 mất đi có thể không đổi 320 EUR; số kiểm soát dương/âm và tập khóa bắt được lỗi.
4. **Phiên công bố tách ứng viên.** B không xuất bản nửa batch lỗi như số đầy đủ. Quy tắc này là thiết kế của fixture, không mặc định mọi sản phẩm SAP đã có cùng cơ chế.
5. **Giữ biên và bằng chứng phục hồi.** Request ID và run ID thật phải nối được với phần dữ liệu đã xử lý; giờ job mới không chứng minh continuity được bảo toàn.

### 4.5. Hồ sơ nghiệm thu đầu-cuối

| Cổng | Điều kiện và thao tác | Kết quả mong đợi |
| --- | --- | --- |
| G1 — đúng tuyến | Xác minh source/client/provider/consumer và mode | Có tài liệu hỗ trợ đúng tổ hợp và định danh thực; chưa có thì HOLD |
| G2 — khởi tạo | Lần theo request khởi tạo của từng subscription tới đích | Mỗi bên có T0 8 khóa/300, dương 345/âm -45, đủ phạm vi |
| G3 — cập nhật | Chạy B1 qua tuyến test được duyệt | T1 8 khóa/265, K02=95, K04 vắng, K01 vẫn 120, K09=-10 |
| G4 — tồn đọng | Dừng riêng consumer B theo cách được duyệt trong bộ thử | A lên T3; B còn phiên T0 và có cảnh báo 660 giây tại 09:17 |
| G5 — phục hồi | Xác minh khả năng đọc lại và dùng thủ tục của consumer cho cùng subscription | B bắt kịp T3 đủ 11 khóa/320, không lẫn run mới với subscription khác |
| G6 — phát lại | Thử lại phần B2 theo cơ chế test đã xác định | Hiện trạng vẫn 11 khóa/320; K07 chỉ một dòng 70, K10 chỉ một dòng 35 |
| G7 — công bố/quyền | Đọc và export PUB_B_T3 bằng danh tính đúng phạm vi | Người toàn phạm vi: 11 khóa/320; U1000: 7 khóa/220, không có dòng công ty 2000 |

U1000 ở T3 nhận đúng **bảy khóa** K01,K02,K03,K05,K06,K09,K10, tổng 220 EUR. Kỳ vọng G7 phải theo đúng phạm vi này; tổng 320 là số kiểm soát toàn phạm vi của vai trò được phép. Không cấp rộng quyền chỉ để hai người thấy cùng tổng.

Nếu G5 không có bằng chứng còn đủ dữ liệu để phục hồi, dừng việc khẳng định “resume là đủ”. Giữ PUB_B_T0 có nhãn cũ, xác định phạm vi có thể thiếu và chuyển người phụ trách phê duyệt phương án tái khởi tạo/nạp lại có đối chiếu. Không dùng giá trị 320 từ A chép sang B làm bằng chứng.

**Phiếu kết luận mẫu `ODQ-WATCH-V1/B-T3`:** đầu ra bàn giao gồm tổ hợp định danh ở mục 2.1, oracle T0–T3 ở mục 4.2, quan sát 09:17 ở mục 4.3 và các lượt dưới đây. Đây là **quan sát giả lập để hướng dẫn nghiệm thu**, không phải log SAP thật. Nhánh G5-bad/G5-R nối tiếp nhau; ca phát lại G6 bắt đầu từ T3 đã sửa. Nhánh thiếu khả năng đọc lại là ca độc lập, không phải kết quả đồng thời của G5-R.

| Lượt và đầu vào | Quan sát giả lập | Quyết định và bằng chứng phải giữ |
| --- | --- | --- |
| G4: A tại T3, B vẫn PUB_B_T0 lúc 09:17 | A đủ 11 khóa/320; B đủ 8 khóa/300, B1 cũ nhất chưa có trong phiên công bố đã 660 giây | A PASS đối chiếu T3; B FAIL độ mới 300 giây và chưa bắt kịp. Giữ request/run của B và bằng chứng phiên T0, không dùng tiến độ A để đóng sự cố B. |
| G5-bad: phục hồi B nhưng ứng viên chỉ tới T2, tự nhận đã tới T3 | 9 khóa, dương 375/âm -55, net 320; thiếu K11/K12 | FAIL cổng đủ dữ liệu dù net đúng. Ứng viên chưa thay PUB_B_T0; giữ biên thực và tập khóa thiếu để tiếp tục điều tra. |
| G5-R: sau xử lý đúng nguyên nhân, B tiếp tục theo thủ tục được duyệt tới cùng T3 | 11 dòng/11 khóa như oracle; K02=95, K04 vắng, K09=-10, K07=70 và K10=35; đủ K11=12/K12=-12; dương 387/âm -67, nhóm R255/W65 | PASS retest fixture tại T3. Giữ liên kết biên nguồn–request–run–candidate và quan sát G5-bad; không coi xóa/chèn tay dòng ở đích là chứng minh đường phục hồi. |
| G6: từ T3 đúng, nhận lại B2 qua cơ chế hiện trạng đã kiểm chứng | Vẫn 11 dòng/11 khóa/320, dương 387/âm -67; K07 và K10 không có bản sao | PASS replay của lô đã thử. Nếu ra 13 dòng/425, FAIL và giữ phiên đã kiểm chứng, không tạo khoản bù -105. |
| G7: sau kiểm tra ứng viên T3, đọc và export theo đúng danh tính | Toàn phạm vi 11 khóa/320; U1000 đúng bảy khóa đã liệt kê và 220 EUR, không có dòng hay tổng ngoài quyền | PASS phần quyền của fixture; chỉ công bố candidate khi mọi cổng cần thiết đạt. Log chia sẻ không chứa credential hay payload rộng quyền. |
| Ngoại lệ G5 độc lập: chưa chứng minh payload cần đọc lại còn khả dụng | Có log request cũ nhưng không đủ bằng chứng tái tạo đoạn thiếu | HOLD phục hồi liên tục và chặn công bố số mới. Bàn giao người có quyền quyết định rebuild/tái khởi tạo theo tài liệu; không đổi subscription hoặc ép xác nhận để bỏ cảnh báo. |

Người theo dõi nguồn xác nhận định danh, request và khả năng đọc lại; người vận hành consumer xác nhận phần đã áp dụng/cách phục hồi; người phụ trách dữ liệu xác nhận oracle và công bố; người kiểm thử quyền xác nhận đúng danh tính. Đây là phân công của tình huống, không phải tên role SAP mặc định. Phiếu mẫu chỉ **PASS đối chiếu fixture** sau G5-R/G6/G7; hỗ trợ của tuyến thực, metadata và trạng thái thực, continuity với thay đổi mới sau T3, hiệu năng và quyền runtime vẫn **NOT_TESTED** nếu chưa thu bằng chứng. Bắt kịp T3 không xóa vi phạm 660 giây đã xảy ra và không tự chứng minh SLA đã đạt lại; cần đo độ mới sau phục hồi theo cùng định nghĩa trước khi đóng phần độ mới của sự cố.

## 5. Theo dõi tồn đọng và phục hồi mà không làm mất dấu vết

### 5.1. Tách dung lượng, số đơn vị và tính đầy đủ

Theo tài liệu chức năng ODQMON, các góc nhìn và tính toán dung lượng có phạm vi riêng; việc tính số liệu mở rộng có thể tốn thời gian. Không coi ô số liệu chưa tính là queue rỗng. Khi cần dùng số dòng/dung lượng, ghi cách lấy, bộ lọc và thời điểm, tránh thao tác nặng không cần thiết trên toàn hệ. Xem [Functions of the Delta Queue Monitor](https://help.sap.com/docs/SAP_NETWEAVER_740/6522d0462aeb4909a79c3462b090ec51/f6eca1dda9974ffabbfa366b06da523e.html).

Bốn câu hỏi vận hành có ích:

- Tồn đọng thuộc subscriber nào, có còn chủ sở hữu không?
- Phần dữ liệu cũ nhất chưa được giải quyết là phần nào, với bằng chứng gì?
- Mức phát sinh so với tốc độ xử lý đang tăng hay giảm qua những lần đo cùng cách?
- Khả năng phục hồi còn đủ không, dựa trên thiết lập giữ dữ liệu và trạng thái thật?

Không lấy dung lượng nén đổi trực tiếp thành số chứng từ. Một chứng từ có thể có nhiều dòng, một dòng có nhiều thay đổi, và ảnh trước/ảnh sau hoặc metadata kỹ thuật không phải tất cả đều là giao dịch cộng được.

### 5.2. Retention là khả năng phục hồi có điều kiện

ODQ giữ dữ liệu phục vụ đọc lại trong khoảng thời gian và điều kiện quản trị tương ứng. FAQ kỹ thuật SAP mô tả mặc định có thể điều chỉnh cho phần dữ liệu đã được các subscriber nhận; điều đó không phải lời hứa vô hạn cho mọi sự cố. Phải kiểm giá trị thực, loại dữ liệu/request, cleanup và trạng thái subscriber, không dùng một con số mặc định trên mạng làm SLA phục hồi. Xem [SAP Operational Data Provisioning — Technical FAQ](https://d.dam.sap.com/x/mtLbmjf/SAP_Operational_Data_Provisioning__ODP_.pdf).

Ví dụ chính sách của dự án học tập, không phải mặc định SAP:

```text
Phát hiện vấn đề dự kiến: 20 phút
Phân tích và xin quyết định: 40 phút
Phục hồi và kiểm tra dữ liệu: 60 phút
Dự phòng: 30 phút
Cửa sổ cần xem xét: 150 phút
```

150 phút là yêu cầu thiết kế phải đem so với khả năng thực, không phải lệnh cấu hình retention. Nếu không đủ, điều chỉnh phương án vận hành/khôi phục được duyệt. Đồng thời tính dung lượng, tải nguồn và yêu cầu giữ thông tin; “tăng retention thật lớn” không thay cho quyết định dung lượng và quản trị.

Retention của log theo dõi run, retention dữ liệu queue và lịch sử dữ liệu ở đích không phải cùng thứ. Có log chứng minh một request từng chạy không bảo đảm payload vẫn đọc lại được. Có snapshot ở đích cũng không tự bảo đảm nối tiếp delta sau đó không thiếu đoạn.

### 5.3. Pause, resume và restart không đồng nghĩa

Trong SAP Datasphere, tài liệu mô tả pause làm dừng việc sao chép ở flow/object nhưng nguồn vẫn theo dõi thay đổi; thời gian dừng dài có thể làm phần logging tăng. Resume tiếp tục xử lý phần thay đổi trong khi pause; restart object bắt đầu lại từ đầu. Với flow có schedule, cách pause cần theo chỉ dẫn dành cho schedule. Xem [Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US).

Điều đó dẫn tới các kiểm soát của dự án:

1. Ghi hành động dự kiến, object nào bị ảnh hưởng và ai phê duyệt.
2. Trước hành động, lưu subscription/run/biên và phiên đích hiện tại.
3. Xác minh trạng thái khả dụng của dữ liệu cần phục hồi, không đoán từ số phút đã trôi qua.
4. Không chọn restart chỉ vì tên nghe giống resume.
5. Sau hành động, kiểm tra tập khóa/amount của biên đã biết, rồi continuity tới thay đổi mới.
6. Không xem tác động của một consumer là thay đổi cho toàn bộ queue hoặc các subscriber khác.

### 5.4. Chẩn đoán theo tầng

| Triệu chứng | Bằng chứng cần phân biệt | Bước xử lý an toàn trong phạm vi được duyệt |
| --- | --- | --- |
| Nguồn có thay đổi nhưng queue chưa thể hiện như dự kiến | PUSH/PULL, điều kiện nguồn, bộ lọc, request và commit thực | Xác minh cơ chế provider và log đúng tuyến trước khi gọi là mất delta |
| Queue có phần mới, B không yêu cầu | Subscription đúng hay cũ, trạng thái/lịch consumer | Kiểm consumer/object và lịch, không tạo thêm subscription tùy tiện |
| Request B có lỗi | Lỗi trích xuất hay truyền; run đích liên quan | Lưu log/ID, phân công tầng gây lỗi và thủ tục phục hồi |
| Request đã truyền nhưng current còn T0 | Staging/current, cách áp dụng, activation/công bố phù hợp đích | Kiểm target và phiên đọc, không ép xác nhận để chữa số |
| Tổng 320 nhưng chỉ 9 khóa | T2 thay vì T3, hoặc mất K11/K12 | Đối chiếu đúng biên, hai khóa và giá trị có dấu |
| Queue lớn dù A khỏe | B hay subscriber khác chưa giải quyết | Đánh giá từng subscription và chủ sở hữu, không chấm dứt hàng loạt |
| Không đọc lại được request cũ | Retention/cleanup, loại request và khả năng consumer | Báo chưa đủ continuity; chuẩn bị phương án rebuild có phê duyệt |
| Chỉ một người thấy thiếu | Quyền/phạm vi/query hoặc cache/phiên | So expected đúng danh tính, không mở rộng quyền để ép khớp |

Hướng dẫn SAP về việc dùng ODQMON để khoanh vùng replication flow nhấn mạnh đường đi qua ODP và consumer. Trong thực hành, bằng chứng tầng nguồn và bằng chứng tầng đích phải được đặt cạnh nhau; không dùng một lỗi ở monitor đích để kết luận mọi phần nguồn đều tốt. Xem [ODP Replication Flow Troubleshooting](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/6463543873.html).

### 5.5. Hồ sơ bàn giao sau sự cố

```text
Incident: ODQ-WATCH-V1 / B chưa bắt kịp
ObservedAt: 09:17 UTC, biên nguồn đã biết T3
Source identity: hệ/client/provider/object đã xác minh
Consumer identity: B / subscription thực / flow-object-run thực
Source request evidence: ID, biên, trạng thái, log đọc được
Published target: PUB_B_T0, 8 khóa, 300 EUR
Candidate: trạng thái và tác động thật; không mặc định từ cờ ODQ
Outstanding: B1-B3 theo phân loại của fixture, đối chiếu với biên thật
Risk: cũ nhất đã biết 660 giây; vượt chính sách 300 giây
Recovery decision: chỉ thủ tục được hỗ trợ và phê duyệt cho consumer B
After recovery: T3, 11 khóa, +387/-67, 320 EUR; đúng nhóm/quyền
Residual: chưa ký nếu thiếu bằng chứng continuity hoặc thử lại không đạt
```

Trong hệ thật, bỏ các giá trị mẫu không phù hợp và điền quan sát thật. Không lưu credential, token truy cập hoặc dữ liệu rộng quyền trong phiếu chia sẻ. Dẫn tới nơi giữ bằng chứng đúng quyền thay vì sao chép toàn bộ payload.

## 6. Bộ ca nghiệm thu độc lập

Mỗi ca sau bắt đầu lại từ điều kiện được nêu, không cộng các lỗi của nhiều ca thành một tổng duy nhất. Kết quả “đạt ca lỗi” nghĩa là phát hiện/xử lý đúng lỗi, không phải mọi nhánh đều được công bố.

| Ca | Thay đổi duy nhất hoặc điều kiện | Kỳ vọng và cổng phải kiểm |
| --- | --- | --- |
| T01 | Khởi tạo đúng cả A và B theo hợp đồng T0 | Mỗi bên 8 khóa/300 EUR, đủ khóa và đúng subscription |
| T02 | B chỉ chạy full thử nghiệm, không có bằng chứng nối delta | HOLD continuity của B; full tốt không thay thế init đúng cơ chế |
| T03 | Init không dữ liệu nhưng đích rỗng và cần lịch sử | FAIL yêu cầu nền T0; không gọi dữ liệu delta mới là toàn bộ |
| T04 | Nhận B1 theo chuẩn | T1 8 khóa/265; K02=95, K04 vắng, K09=-10, K01 còn |
| T05 | Cộng after-image K02 như dòng mới, các thao tác B1 khác đúng | 9 dòng vật lý, 8 khóa, 345 EUR; FAIL, vì còn K02 cũ 80 |
| T06 | Áp B1 nhưng bỏ thao tác xóa K04 | 9 khóa/305 EUR; FAIL tập khóa và delete semantics |
| T07 | Hiểu K09 là lệnh xóa K01, bỏ cả K09 và K01 sau B1 chuẩn | 6 khóa/155 EUR; FAIL vì mất phát sinh gốc và dòng âm |
| T08 | A lên T3, B vẫn T0 tại 09:17 | A PASS fixture; B chưa bắt kịp, tuổi tồn đọng cũ nhất 660 giây |
| T09 | Đích chỉ tới T2 nhưng báo đã ở T3 | Net 320 khớp; FAIL vì thiếu K11/K12 và chỉ có 9 khóa |
| T10 | Đích T3 bị mất K05/K06 | 9 khóa/320, dương 362/âm -42; FAIL dù net giữ nguyên |
| T11 | T3 nhận lại B2 nhưng append hai after-image 70 và 35 | 13 dòng vật lý, 11 khóa phân biệt, 425 EUR; FAIL phát lại |
| T12 | T3 nhận lại B3 nhưng append hai dòng +12/-12 | 13 dòng vật lý, 11 khóa, net 320; FAIL trùng dòng dù net đúng |
| T13 | Lần delta 0 dòng và biên hiển thị không đổi | Không tự FAIL; đối chiếu expected của provider/request và thay đổi nguồn trước khi kết luận |
| T14 | B đổi sang subscription mới cùng tên hiển thị | Chưa chứng minh nối tiếp; kiểm technical ID, init và biên, không ghép lịch sử tùy ý |
| T15 | Request nguồn đã xác nhận, target bị mapping sai nhóm | Chưa đạt báo cáo; kiểm khóa/amount/nhóm và phiên thay vì chỉ trạng thái nguồn |
| T16 | Cần đọc lại phần đã không còn khả dụng theo bằng chứng quản trị | HOLD phục hồi liên tục; không tự sửa metadata queue, cần phương án có phê duyệt |
| T17 | U1000 đọc T3 | Đúng 7 khóa/220 EUR; không lấy 320 toàn phạm vi làm expected quyền |
| T18 | Khôi phục B đúng thủ tục rồi có một thay đổi test mới theo hợp đồng | B phải đúng T3 và nhận tiếp thay đổi mới; bắt kịp một biên chưa đủ chứng minh continuity lâu dài |

Ở T07, diễn giải điều kiện là lấy trạng thái T1 đúng rồi bỏ K01=120 và K09=-10: `265 - 120 - (-10) = 155`. Đây là ca riêng, không ghép với T05 hay T06.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc bằng chứng làm lộ | Cách sửa |
| --- | --- | --- |
| Tìm queue theo tên DataSource nhưng quên hệ/client | Quan sát queue của môi trường khác | Ghi đủ tổ hợp định danh và xác minh trước khi đọc trạng thái |
| Dùng A đã chạy tốt để xác nhận B | B còn T0 nhưng bị ký bắt kịp | Theo dõi subscriber/subscription và đích riêng |
| Gọi lần full là khởi tạo delta | Không có bằng chứng nối từ nền sang thay đổi | Kiểm request/mode và continuity theo consumer được chọn |
| Lấy giờ job làm token nguồn | Có thể bỏ hoặc lặp phần thay đổi | Giữ biên kỹ thuật do tuyến hỗ trợ, không tự sửa |
| Xem ô chưa tính dung lượng như số 0 | Báo nhầm queue rỗng | Xác minh phạm vi và trạng thái tính metrics |
| Đòi mọi provider có unit mới ngay khi nghiệp vụ commit | Chẩn đoán nhầm nguồn PULL | Kiểm cơ chế extractor và request theo tài liệu |
| Cộng bản ảnh 95 như giao dịch mới | T05 lên 345 thay 265 | Áp đúng semantics và khóa, kiểm giá trị K02 sau cập nhật |
| Xem dòng âm như delete | Mất chứng từ gốc và lịch sử điều chỉnh | Phân biệt operation với dấu amount và kiểm K01/K09 |
| Chỉ so net 320 | Không thấy mất cặp hoặc replay triệt tiêu | So dòng vật lý, distinct, tập khóa, amount và dương/âm |
| Đóng request hoặc xóa subscription để mất cảnh báo | Có thể phá dấu vết/khả năng tiếp tục | Chỉ xem và thu bằng chứng; hành động quản trị theo runbook, quyền và phê duyệt |
| Chọn restart thay resume vì đều là “chạy lại” | Có thể tạo việc nạp lại ngoài dự kiến | Đọc tác động đúng sản phẩm/object, ghi biên trước/sau |
| Tin retention mặc định là SLA phục hồi | Request cần thiết có thể không còn khả dụng | Kiểm thiết lập, cleanup và payload cần đọc lại theo tình huống thật |
| Chứng nhận báo cáo từ trạng thái request | Mapping, activation, quyền hoặc phiên vẫn sai | Nối nguồn–consumer–target–report cùng biên |
| Chép log/raw rộng quyền vào phiếu chung | Lộ chứng từ hoặc credential | Chia sẻ ID/liên kết đúng quyền và dữ liệu tối thiểu cần thiết |

## Bài thực hành

Các bài dùng fixture ở mục 4, độc lập trừ khi đề nói khác. Không thao tác SAP thật và không tự thay đổi trạng thái queue. Hãy viết cả phép tính và quyết định có phạm vi.

### Bài 1 — Chốt tình trạng của hai subscriber

Tại 09:17 UTC, A có PUB_A_T3 đủ 11 khóa/320 EUR. B có PUB_B_T0 đủ tám khóa/300 EUR; request liên quan B1 chưa xác nhận theo monitor, ứng viên consumer lỗi đã được xác minh chưa công bố. B1 commit 09:06, B2 09:10 và B3 09:15; chính sách độ mới là 300 giây.

1. Tính tuổi thay đổi tồn đọng cũ nhất đã biết của B.
2. A tốt có đủ để ký B không? Những ID nào cần nối khi điều tra B?
3. Có được kết luận request chưa xác nhận nghĩa là đích chưa ghi dữ liệu nào không?

### Bài 2 — Tổng đúng nhưng biên sai

Đích X tại biên tự nhận T3 có đúng trạng thái T2: chín khóa, dương 375, âm -55, net 320 EUR. Đích Y cũng ở T3, có K11/K12 nhưng bỏ K05/K06 và giữ mọi giá trị khác đúng.

1. Nêu count và dương/âm/net của Y.
2. X và Y có đạt T3 không? Liệt kê khóa thiếu của từng bản.
3. Viết một tiêu chí Given–When–Then bắt được cả hai lỗi mà không chỉ so tổng.

### Bài 3 — Bản ảnh và dòng âm

Bắt đầu từ T0. Một bản hiện thực sai giữ K02 cũ 80 và append after-image K02=95; các thao tác B1 còn lại được áp đúng. Một ca khác bắt đầu từ T1 đúng nhưng xóa cả K01 và K09 vì cho rằng dòng tham chiếu âm thay cho chứng từ gốc.

1. Tính tổng, dòng vật lý và khóa phân biệt của ca thứ nhất.
2. Tính tổng và số khóa của ca thứ hai.
3. Nêu cách kiểm chứng lại sau sửa mà không sửa amount nguồn để ép khớp.

### Bài 4 — Retention và lựa chọn hành động

B đã gián đoạn. Nhóm có log cho biết request cũ từng được truyền, nhưng chưa có bằng chứng payload còn đọc lại được hoặc target đã áp dụng phần nào. Một người đề xuất xóa subscription cũ rồi tạo lại vì tên queue vẫn còn, hoặc chọn restart object và gọi đó là resume.

1. Vì sao hai đề xuất chưa đủ cơ sở?
2. Cần thu những thông tin nào trước khi người có quyền quyết định phục hồi?
3. Khi chưa chứng minh continuity, báo cáo đang công bố nên được mô tả thế nào?

### Bài 5 — Phát lại và phạm vi quyền

T3 chuẩn có 11 dòng/11 khóa/320 EUR. Một lỗi replay append lại B2 với K07=70 và K10=35, không thay giá trị cũ. Ca riêng khác append lại B3 với K11=12 và K12=-12. U1000 chỉ có quyền công ty 1000.

1. Tính số dòng vật lý, distinct và tổng của hai ca replay.
2. Kỳ vọng đúng của U1000 ở T3 là những khóa nào và bao nhiêu EUR?
3. Viết tiêu chí cho export và giải thích vì sao U1000 không cần thấy 320 EUR để đối chiếu.

### Bài 6 — Một lần delta rỗng

Đúng subscription B vừa bắt kịp T3. Một lần yêu cầu tiếp theo trả 0 dòng; biên TSN hiển thị vẫn như trước. Trong ca A, nguồn thử nghiệm thật sự không có thay đổi thuộc phạm vi. Trong ca B độc lập, nhóm nghiệp vụ xác nhận có thay đổi liên quan nhưng chưa xác minh provider PUSH/PULL và selection của request.

1. Kết luận nào có thể đưa ra ở mỗi ca?
2. Nêu thứ tự kiểm tra tiếp cho ca B.
3. Có được tự tăng biên hoặc đóng request để buộc monitor trông mới hơn không?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Từ 09:06 tới 09:17 là 660 giây, vượt 300. A chỉ chứng minh nhánh A ở T3, không ký thay B. Cần hệ/client/provider/object, queue, subscriber và subscription B, request nguồn/biên, run/object consumer, trạng thái staging/current và phiên công bố. Không suy đích không ghi từ cờ chưa xác nhận; fixture cho riêng bằng chứng ứng viên chưa công bố, còn phần ghi trung gian vẫn phải xác minh theo consumer.

**Bài 2.** Y có chín khóa, dương `387 - 25 = 362`, âm `-67 + 25 = -42`, net 320. X thiếu K11/K12; Y thiếu K05/K06. Cả hai FAIL T3. GWT mẫu: Given oracle T3 và danh tính toàn phạm vi được duyệt, When đọc current/export cùng biên, Then phải có đúng 11 khóa kỳ vọng, một dòng mỗi khóa, amount/nhóm từng khóa khớp, dương 387 và âm -67; thiếu bất cứ cặp nào vẫn FAIL dù net bằng 320.

**Bài 3.** Ca thứ nhất 9 dòng vật lý, 8 khóa phân biệt, `265 + 80 = 345 EUR`. Ca thứ hai 6 khóa, `265 - 120 + 10 = 155 EUR`. Sửa semantics ở tầng gây lỗi, tái kiểm bằng thủ tục test được duyệt: đúng T1 tám khóa, K02 một dòng 95, K04 vắng, K01 120 và K09 -10 cùng còn; tổng 265, dương 320/âm -55. Không thêm dòng bù hoặc đổi chứng từ nguồn.

**Bài 4.** Queue/tên hiển thị còn tồn tại không chứng minh payload cần thiết còn đọc lại được, subscription mới không tự nối continuity cũ và restart không đồng nghĩa resume. Thu technical ID/biên/trạng thái nguồn, consumer/run, phần dữ liệu đã áp dụng và công bố, khả năng đọc lại, thiết lập retention/cleanup, phạm vi quyền và ảnh hưởng tới các bên khác. Khi chưa đủ bằng chứng, giữ nhãn phiên đã kiểm chứng gần nhất và cảnh báo chưa bắt kịp; không ký số mới đầy đủ. Chuẩn bị quyết định có thẩm quyền về phục hồi hoặc rebuild, không tự quản trị queue.

**Bài 5.** Replay B2: 13 dòng vật lý, 11 distinct, `320 + 70 + 35 = 425 EUR`. Replay B3: 13 dòng vật lý, 11 distinct, net 320 vì +12/-12 triệt tiêu. U1000 có bảy khóa K01,K02,K03,K05,K06,K09,K10, tổng `120+95-20+25-25-10+35=220 EUR`. Export phải đúng bảy khóa và một dòng mỗi khóa, không lộ company 2000 qua raw, tổng hoặc log. 320 thuộc phạm vi rộng hơn, không phải expected quyền của người chỉ xem 1000.

**Bài 6.** Ca A có thể là lần delta rỗng hợp lệ khi đúng provider/request/phạm vi đã được xác nhận; không tự coi biên giữ nguyên là lỗi. Ca B chưa đủ căn cứ kết luận mất hay không mất delta. Kiểm nguồn và commit, scope/selection, cơ chế PUSH/PULL, request/biên và trạng thái, sau đó consumer/target/report cùng phiên; giữ khóa ví dụ để đối chiếu. Không tự sửa biên, ép xác nhận hoặc đóng request cho đẹp monitor.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ tên DataSource chưa đủ xác định một hàng đợi cần theo dõi?
2. Full load và delta initialization khác nhau ở bằng chứng nào?
3. Tại sao batch B1 của bộ thử không bắt buộc tương ứng một ODQ request hoặc unit?
4. Một request đã xác nhận có chứng minh dashboard cộng đúng amount và giữ đúng quyền không?
5. Vì sao T2 và T3 cùng 320 EUR nhưng chưa thể coi tương đương?
6. Log run còn tồn tại có bảo đảm dữ liệu queue vẫn đọc lại được không?
7. Trong trường hợp B tồn đọng, tại sao cần nhìn thay đổi cũ nhất chưa xử lý thay vì chỉ thay đổi mới nhất?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Cần hệ/client, provider/context, object/queue và subscriber/subscription; trùng tên không chứng minh cùng dữ liệu hay cùng tiến độ.
2. Full chứng minh một tập được đọc; init còn cần xác định subscription, nền dữ liệu hoặc cơ sở không dữ liệu và cách nối tới delta của consumer đã chọn.
3. B1 là cách chia phép tính học tập; sản phẩm có cách gói/truyền riêng. So cùng đơn vị và biên, không ép số sự kiện bằng số unit.
4. Không. Phải kiểm cách áp dụng ở target, mapping, phiên công bố, query/measure và danh tính đọc.
5. T3 có thêm K11/K12, count 11 thay 9 và dương/âm thay đổi; net bù nhau không chứng minh đủ dòng.
6. Không. Retention log, retention payload và lịch sử ở đích khác nhau; cần bằng chứng khả dụng thật cho phần phải đọc lại.
7. B1 có thể đã quá chính sách dù B3 rất mới; nhìn riêng B3 bỏ qua đoạn đã chậm lâu nhất và làm nhẹ sai mức độ tồn đọng.

</details>

## Checklist nghiệm thu theo dõi ODP

- [ ] Đã xác minh tuyến nguồn–release–interface–consumer–mode được hỗ trợ.
- [ ] Hồ sơ giữ đúng hệ nguồn/client/provider/object và queue.
- [ ] Mỗi subscriber/subscription được nhận diện riêng bằng technical ID.
- [ ] Request khởi tạo và nền dữ liệu được nối với kết quả consumer.
- [ ] Phương án khởi tạo không dữ liệu có cơ sở về lịch sử và continuity.
- [ ] Biên kỹ thuật không bị thay bằng ngày ghi sổ hoặc giờ job.
- [ ] Trạng thái request nguồn, run consumer và phiên công bố được phân biệt.
- [ ] PUSH/PULL và ý nghĩa lần 0 dòng được kiểm theo provider.
- [ ] Count ở queue/request/unit không bị đánh đồng với số chứng từ hiện hành.
- [ ] Đích được đối chiếu đúng khóa, amount, nhóm, dương/âm và biên.
- [ ] Ca update, dòng âm, delete được hỗ trợ và replay có expected riêng.
- [ ] Tồn đọng được đo bằng định nghĩa rõ; thiếu dữ kiện thì không bịa độ trễ.
- [ ] Khả năng đọc lại, retention và cleanup thực tế đã được người có quyền kiểm.
- [ ] Không dùng thao tác quản trị queue để che lỗi hoặc bỏ qua continuity.
- [ ] Thủ tục phục hồi và ảnh hưởng tới các subscriber khác được xét riêng.
- [ ] Log/payload và export được chia sẻ đúng phạm vi, không có credential.
- [ ] Kết luận phân biệt PASS fixture, phần chờ runtime và điều kiện ký production.

## Tài liệu tham khảo

Bộ dữ liệu, mã logic, chính sách 300 giây, bảng cổng và kết quả số trong bài là tình huống học tập tự thiết kế. Những nguồn sau hỗ trợ kiểm chứng ngữ nghĩa/công cụ, không phải bằng chứng rằng đã chạy ca này trên SAP thật. Chọn đúng edition, release và loại consumer trước khi áp dụng; hướng dẫn thao tác quản trị trong tài liệu chỉ được người có quyền dùng theo quy trình được duyệt.

1. [SAP Help — Monitoring Delta Queues](https://help.sap.com/docs/ABAP_PLATFORM_NEW/f1afe2b5ff9d4b5d82d2c58051ffefc5/7b5bce89037f4897a69b02ecda028517.html?locale=en-US): các góc nhìn queue, subscription, request, unit và quan hệ giữa provider/consumer.
2. [SAP Learning — Implementing Delta Loads with ODP_SAP](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap): ngữ cảnh Delta DTP, khởi tạo và điểm cần cân nhắc khi chọn phương án không dữ liệu trong BW/4HANA.
3. [SAP Help — Replication Flow for ODP SAPI Datasources from On-Premise to SAP Datasphere](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518621673.html): tuyến SAPI cụ thể, khác biệt PUSH/PULL và kiểm chứng đầu-cuối.
4. [SAP Help — Details of ODQMON](https://help.sap.com/docs/SUPPORT_CONTENT/bwdabc/3361382411.html): trường nhận diện, TSN và ví dụ request delta rỗng; đối chiếu ngữ nghĩa của phiên bản thực.
5. [SAP Help — Monitoring Requests in the Delta Queue Monitor](https://help.sap.com/saphelp_gbt10/helpdata/en/72/eb60cd5e984b29a079b58b47d5b178/content.htm?no_cache=true): phân tích request/log, tham chiếu có phiên bản; không dùng nút quản trị thay cho chẩn đoán.
6. [SAP Help — Functions of the Delta Queue Monitor](https://help.sap.com/docs/SAP_NETWEAVER_740/6522d0462aeb4909a79c3462b090ec51/f6eca1dda9974ffabbfa366b06da523e.html): phạm vi các view, tính metrics và chức năng giám sát.
7. [SAP — Operational Data Provisioning, Technical FAQ](https://d.dam.sap.com/x/mtLbmjf/SAP_Operational_Data_Provisioning__ODP_.pdf): khả năng, phạm vi hỗ trợ và lưu ý vận hành/retention; dùng bản chính thức hiện hành khi kiểm tra.
8. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US): tác động pause/resume/stop/restart và ngữ cảnh flow/object/schedule của Datasphere.
9. [SAP Help — ODP Replication Flow Troubleshooting: Use ODQMON to Isolate Source Extraction Issues](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/6463543873.html): khoanh vùng tầng nguồn ODP và replication flow, không đồng nhất lỗi ở đích với lỗi nguồn.

# Thiết lập xử lý lỗi và đọc bản ghi bị từ chối

> **Trọng tâm bài học:** Thiết kế xử lý lỗi DTP bằng phạm vi, bước phát hiện và chuỗi danh tính nối từng bản ghi bị từ chối về dữ liệu nguồn. **Nguyên tắc cốt lõi:** Tách nguyên nhân, dòng bị giữ theo nhóm, dữ liệu bị lọc và receipt nhận lại; chỉ kết luận tính đầy đủ sau đối chiếu từng khóa và bản sửa có căn cứ, không dựa vào màu request.

## Mục tiêu học tập

- Phân biệt chính sách xử lý kỹ thuật, tính đầy đủ của dữ liệu và quyền sử dụng báo cáo bằng ba cổng độc lập.
- Phân loại đủ 18 receipt và 16 source line thành ACCEPT, CAUSE, BLOCKED, FILTERED và REPLAY theo hợp đồng lab.
- Truy vết L09 và L06 tới đúng K, bước/lý do, root và artifact cần thiết mà không sửa nhầm dòng hợp lệ.
- Tính số K, tiền riêng từng currency và sáu bucket trước sửa, sau ba sửa và sau đủ bốn sửa.
- Kiểm chứng provenance, replay correction, lỗi cuối batch và các phản chứng giữ tổng nhưng sai payload hoặc thiếu zero.
- Bàn giao hồ sơ có PASS/HOLD và tiêu chí nghiệm thu, đồng thời chỉ rõ release, quyền và runtime SAP chưa được xác minh.

## 1. Đích đến không phải là một request màu xanh

Một lần chuyển dữ liệu có thể đã hoàn thành theo lựa chọn xử lý kỹ thuật nhưng báo cáo vẫn thiếu dòng chứng từ. Ngược lại, một request báo lỗi không tự cho biết tất cả dòng hợp lệ đã bị mất. Người phân tích cần trả lời ba câu riêng: lỗi phát sinh ở biên nào, từng dòng đang ở trạng thái nào, và phạm vi báo cáo đã được chứng minh đầy đủ đến đâu.

Bài thuộc chương **Biến đổi và DTP** của module **SAP Data Analytics**. Trọng tâm là đặc tả cách xử lý lỗi khi truyền dữ liệu, đọc bằng chứng của bản ghi bị từ chối và lập điều kiện đối soát trước, sau một phương án sửa. Đây không phải bài chọn lại kiến trúc lưu trữ aDSO hoặc hướng dẫn thao tác phục hồi hệ thống sản xuất.

**Ranh giới thực hành:** mọi hệ nguồn, request, receipt, ticket, quyền, bản ghi và mã lỗi trong bài đều là dữ liệu tổng hợp. Không có kết nối SAP, truy vấn tenant, chạy DTP, sửa DTIS, sửa master, thay status, retry, activation, xóa request, cấu hình hay phát hành thật. Oracle JavaScript chỉ xử lý object và mảng trong bộ nhớ. Nhãn PASS của oracle không chứng nhận runtime, phân quyền, tính đầy đủ nguồn hoặc khả năng phục hồi SAP.

Sản phẩm học tập là hồ sơ ERROR-LAB-007-v1 gồm hợp đồng phạm vi, lựa chọn xử lý lỗi có điều kiện, bảng disposition từng dòng, chuỗi truy vết từ lỗi về raw và gói đối chiếu độc lập. Một người khác phải tái tính được kết luận mà không cần tin vào màu của màn hình.

### 1.1. Hai tình huống trông giống nhau nhưng không cùng nguyên nhân

- Dòng có số tiền dạng chuỗi không hợp lệ không tạo được target candidate. Đây là lỗi dữ liệu tại bước biến đổi trong fixture.
- Dòng hợp lệ bị giữ vì một item khác cùng chứng từ lỗi không phải tự nó sai số tiền. Đây là quyết định giữ theo nhóm của hợp đồng lab.
- Dòng ngoài công ty được chọn không phải dòng lỗi cần sửa để đưa vào báo cáo hiện tại. Đó là FILTERED có lý do và phạm vi.
- Receipt nhận lại đúng một payload đã có không phải giao dịch mới. Nó được ghi nhận là REPLAY, không làm tăng số dòng nghiệp vụ.

Nếu gộp bốn loại này thành một cột “rejected”, người vận hành có thể sửa nhầm dòng lành, nới bộ lọc trái phạm vi hoặc cộng lại chứng từ đã nhận.

### 1.2. Đọc evidence theo thứ tự, không thử thao tác để đoán trạng thái

Trình tự rà hồ sơ trong bài là: xác định đúng biên và phiên bản; kiểm phạm vi; đối chiếu tập receipt và source line; đọc bước phát hiện lỗi; tách nguyên nhân với ảnh hưởng; kiểm candidate hợp lệ; cuối cùng mới đánh giá phương án xử lý được phép trên giấy. Không dùng một lần chạy lại thật để tìm hiểu xem lần trước đã ghi được gì.

Một log không có row reference có thể chỉ đủ kết luận lỗi ở package. Một row reference có thể chỉ tới dòng tại một bước trung gian chứ không trực tiếp là khóa chứng từ. Khi bằng chứng thiếu, ghi rõ CHƯA XÁC MINH mối nối nào, không tự tạo quan hệ một-một.

## 2. Chọn chính sách xử lý lỗi bằng yêu cầu nghiệp vụ

Tài liệu SAP về tùy chọn xử lý lỗi phân biệt nhóm dừng không cập nhật với nhóm lưu bản ghi lỗi và tiếp tục dữ liệu hợp lệ. Trong nhóm tiếp tục, lựa chọn trạng thái thất bại hoặc thành công ảnh hưởng điều kiện dữ liệu hợp lệ được đưa ra báo cáo và các bước tiếp theo. Vì vậy trạng thái kỹ thuật phải được đọc cùng lựa chọn đã áp dụng. Bảng dưới là bản tóm ý để thảo luận thiết kế, không phải lệnh bật một lựa chọn. [SAP BW/4HANA 2.0 Modeling User Guide 2021: Options for Error Handling, trang 525–526](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/2021.00/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=525)

| Ý định thiết kế | Câu hỏi cần chốt | Bằng chứng không được bỏ |
|---|---|---|
| Dừng khi gặp lỗi | Phạm vi nào không được cập nhật; có khả năng truy đúng dòng hay chỉ package? | Option thực, bước/package, trạng thái đích, phần đã hoặc chưa ghi có evidence |
| Giữ lỗi, xét dữ liệu hợp lệ có kiểm soát | Ai kiểm và ai quyết định tính sẵn sàng theo quy trình được phép? | Tập hợp lệ, tập còn lỗi, nhóm phụ thuộc và giới hạn báo cáo |
| Giữ lỗi, tiếp tục luồng theo cơ chế cho phép | Người đọc có hiểu dữ liệu chưa đầy đủ và hậu quả của downstream tự tiếp tục? | Chỉ báo thiếu, scope chưa đạt và đối chiếu sau xử lý |

Trong tài liệu 2021, lựa chọn cập nhật phần hợp lệ nhưng đặt request thất bại khác với lựa chọn đặt thành công. Không diễn giải “đã có dữ liệu hợp lệ” thành “đã được phát hành” cho mọi lựa chọn. Tên option, giao diện và điều kiện runtime phải được đối chiếu đúng bản cài đặt, không sao chép máy móc hướng dẫn của BW cổ điển hoặc một support package khác.

Sơ đồ mô tả việc phân loại **fixture**, không mô phỏng các bước thực thi hoặc status machine của SAP. Nhánh tái đánh giá dùng snapshot đã sao chép, không là lệnh chạy error DTP.

```mermaid
flowchart TD
    A["Manifest 16 source line và 18 receipt"] --> B["Kiểm header, identity và payload nhận lại"]
    B -->|Cùng source line và payload| C["2 REPLAY: giữ lịch sử, không thêm nghiệp vụ"]
    B -->|16 source line duy nhất| D["Kiểm scope company và period"]
    D -->|Ngoài scope| E["2 FILTERED: giữ lý do, không sửa để nhập scope"]
    D -->|14 dòng trong scope| F["Kiểm logic biến đổi và target"]
    F -->|Lỗi riêng| G["4 CAUSE: ghi stage, reason và root"]
    F -->|Không lỗi riêng| H["Kiểm nguyên nhân trong nhóm G"]
    G --> I["Pending 5: 4 CAUSE và 1 BLOCKED"]
    H -->|Cùng nhóm có root| J["L06 BLOCKED theo L07"]
    J --> I
    H -->|Nhóm không lỗi| K["9 ACCEPT: đối chiếu candidate độc lập"]
    K --> L["HOLD toàn scope dù technicalLabel SUCCESS"]
    I --> L
    L --> M["Bốn artifact có provenance và cổng quyền lab"]
    M --> N["Tái đánh giá: 14 K, sáu bucket và full-row diff"]
    N --> O["PASS logic; SAP và reporting chưa xác minh"]
```

### 2.1. Ba cổng độc lập trong hồ sơ

**Cổng kỹ thuật** trả lời request xử lý theo cơ chế nào và báo trạng thái gì. **Cổng dữ liệu** trả lời tập K, payload và disposition có khớp phạm vi đã chốt không. **Cổng quyền và sử dụng** trả lời ai được xem bằng chứng, sửa dữ liệu, chấp thuận báo cáo hoặc thao tác hệ thống.

Không cổng nào thay hai cổng còn lại. Đủ quyền xem log không tự cho quyền sửa dòng. Phần ACCEPT khớp không làm biến mất REJECT. Thay overall status theo một quyền kỹ thuật không phải bằng chứng số liệu đầy đủ.

Đối với báo cáo chốt kỳ trong case này, người thiết kế yêu cầu giữ toàn bộ chứng từ khi có item lỗi. Việc cho xem tập hợp lệ như một báo cáo tạm chỉ có thể là quyết định khác có nhãn phạm vi rõ, không được trình bày như kết quả toàn kỳ.

### 2.2. Phiếu cấu hình cần mô tả ý định gì?

| Mục | Nội dung thiết kế cần có | Không điền bằng suy đoán |
|---|---|---|
| Biên | DTP nguồn–Transformation–đích và phiên bản logic | Tên gần giống không xác nhận cùng đối tượng |
| Applicability | Sản phẩm, release/SP, runtime và loại đích | JavaScript PASS không xác nhận ABAP/HANA |
| Phạm vi | Công ty, kỳ, nguồn/client, cut và filter | “Toàn bộ dữ liệu” không có bộ lọc bất biến |
| Ngưỡng dừng | Loại lỗi nào dừng kết luận hoặc giữ nhóm | Ngưỡng lỗi kỹ thuật không thay ngưỡng chấp nhận nghiệp vụ |
| Truy vết | Cách nối request/run/package/source line với K | Số thứ tự tại hai bước không mặc nhiên bằng nhau |
| Tiếp tục | Điều gì được đọc như tạm, phần nào chưa đủ | Màu xanh không che pending |
| Xử lý sau lỗi | Loại artifact, owner và quyền cần chứng minh | Không dùng token trong bài làm giấy phép thật |

Trong bài không đặt một con số “cho phép bỏ qua tối đa X lỗi” cho hệ thống thật. Thiếu một dòng zero vẫn có thể vi phạm yêu cầu đủ chứng từ. Một lỗi tiền nhỏ trong nhóm có ràng buộc pháp lý cũng không được tự coi là chấp nhận được.

## 3. Định vị lỗi theo bước và giữ chuỗi danh tính

SAP mô tả kiểm tra lỗi ở Transformation, khi cập nhật một số loại bảng master/text, khi cập nhật đích DataStore hoặc kiểm tra tham chiếu. Các bước không phải một lớp duy nhất. Temporary storage, khi có theo cấu hình, giúp phân biệt lỗi xuất hiện ở bước nào. Case dưới chỉ mô hình hóa hai bước LOGIC_TRANSFORM và LOGIC_TARGET_CHECK; chúng không tái tạo toàn bộ danh sách kiểm tra SAP. [SAP Help: Handling Data Records with Errors](https://help.sap.com/docs/PRODUCT_ID/c785be6ce177492a825d45527a2a389d/42fbd598481e1a61e10000000a422035.html)

| Lớp danh tính | Trả lời câu hỏi | Ví dụ giả lập |
|---|---|---|
| Scope/cut | Tập nào được hứa đối chiếu? | ERROR-LAB-007-v1/CUT-01 |
| Request | Lần xử lý thuộc phạm vi nào? | SYN-REQ-007 |
| Run | Lần thực thi trong request nào? | SYN-RUN-1 |
| Receipt | Lần nhận cụ thể nào? | RC01–RC18 |
| Source line/revision | Bản nội dung nguồn nào được nhận? | L07/rev1 |
| K nghiệp vụ | Dòng chứng từ nào? | source/client/company/year/ledger/doc/item |
| Nhóm G | Những item nào cần giữ cùng nhau trong lab? | K bỏ item, vẫn đủ namespace |
| Error/correction artifact | Điều gì giải thích quyết định? | E-L07, LAB-C07 |

Một request có thể có nhiều run. Một source line có thể đến nhiều receipt. Một G có nhiều K. Source line là nhãn fixture, không được dùng thay K khi đối chiếu nguồn–báo cáo. Nếu chỉ giữ doc=7001, L01 và L16 trông giống nhau dù thuộc hai nguồn; nếu bỏ item, L01 và L02 bị gộp.

SAP Request Monitor cho phép xem các bước và message theo request/package; chi tiết là nơi tìm mối nối với Transformation và temporary storage nếu được cấu hình. Tài liệu cũng mô tả Repair tạo run ID mới cho lần thử package lỗi. Vì vậy run mới không tự là chứng từ mới hoặc chứng nhận phần lỗi đã được sửa. Bài chỉ đọc ý nghĩa evidence này, không gọi Repair hay thay trạng thái. [SAP Help: Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html)

### 3.1. Error row phải đủ giải thích, không cần chứa bí mật

Phiếu lỗi nên giữ source line/revision, K hoặc lý do chưa tạo được K, bước, rule/check, error code, giá trị gốc tối thiểu, nguyên nhân và nhóm bị ảnh hưởng. Không chép credential, endpoint bí mật hoặc toàn bộ hồ sơ cá nhân vào log để “dễ debug”.

Giá trị gốc và target candidate là hai artifact khác nhau. L07 có amountMinor là chuỗi oops; không thể viết số 0 vào raw rồi nói nguồn đã gửi zero. L09 có target candidate hợp kiểu nhưng bị kiểm tham chiếu customer chặn ở bước sau; việc có amount không làm nó thành ACCEPT.

### 3.2. Nguyên nhân và ảnh hưởng phải liên kết, không nhập chung

Trong hợp đồng lab, G của L06/L07 được giữ nguyên chứng từ. L07 là CAUSE vì AMOUNT ở bước LOGIC_TRANSFORM. L06 là BLOCKED vì G có E-L07; nó không có AMOUNT error. Bản đọc lỗi phải chỉ ra roots=[L07] để tránh sửa amount=30000 vốn hợp lệ của L06.

Chính sách giữ cả G là **yêu cầu tự thiết kế của fixture**. Nó không khẳng định mọi tùy chọn semantic grouping hoặc mọi SAP HANA/ABAP runtime luôn đưa cùng tập record vào error stack. Khi hiện thực, phải kiểm metadata, extraction grouping, Transformation và release; không suy từ tên “semantic” rằng khóa nhóm có thể bỏ source hoặc client.

SAP Learning nêu Extraction Grouped By và vai trò DTIS trong luồng BW/4HANA, đồng thời phân biệt runtime Transformation. Bài dùng các khái niệm đó làm câu hỏi cần evidence, không lấy oracle làm mô phỏng cơ chế package hoặc giao dịch SAP. [SAP Learning: Optimizing Data Loading](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/optimizing-data-loading_aa63ce39-4338-4a10-94a9-e1244efd9731)

## 4. Đọc error stack/DTIS đúng vai trò và vòng đời

DTIS có thể phục vụ xử lý lỗi cũng như các mục đích trung gian khác. Vì vậy “có DTIS” không đồng nghĩa “tất cả record ở đây đều là lỗi gốc”. Tài liệu SAP mô tả record lỗi được lưu khi error handling áp dụng, xử lý tiếp bằng error DTP, và vòng đời dữ liệu phụ thuộc trạng thái request cùng cấu hình lưu tạm. Không coi DTIS là kho audit bất biến của mọi dòng đã thành công. [SAP Help: Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/42fa1acfcf2c1aa2e10000000a422035.html)

Từ đó, hồ sơ cần phân biệt ba bằng chứng: artifact lỗi còn cần xử lý; artifact provenance đã được phép lưu cho đối soát; và trạng thái đích được đọc tại cut. Trống error stack sau một chuỗi xử lý không tự chứng minh tập K cuối đã đầy đủ. Ngược lại, một record được giữ vì lý do trung gian không tự chứng minh báo cáo thiếu.

Trong case, tên logicalStack chỉ là danh sách CAUSE và BLOCKED trong bộ nhớ. Nó không phải ảnh trích xuất DTIS, không có tên bảng vật lý SAP và không chứng minh quyền đọc hoặc sửa DTIS. Thông tin quyền thật phải kiểm theo quy trình quản trị của landscape, độc lập với dữ liệu bài tập.

### 4.1. Đừng “xóa lỗi” bằng cách làm mất bằng chứng

Đổi dòng thành FILTERED, bỏ pending khỏi báo cáo hoặc xóa khỏi danh sách để đếm lỗi về 0 không phải phương án sửa hợp lệ. Một resolution cần liên kết từ raw lỗi đến bản sửa, lý do, artifact chấp thuận, trường được sửa và expected sau sửa.

Trong lab có bốn correction artifact chỉ cho bốn trường cụ thể. Không artifact nào cho đổi K, kỳ hay công ty. L06 là BLOCKED nên không có artifact sửa raw; nó được xét lại khi nguyên nhân L07 đã hết theo hợp đồng nhóm. Thêm một correction cho L06 để cưỡng bức ACCEPT sẽ bị oracle từ chối.

### 4.2. “Repair request” và “xử lý record lỗi” không cùng một thứ

Một nhánh có thể là thử lại bước/package theo semantics request đã được xác minh. Nhánh khác là sửa dữ liệu hoặc tham chiếu có bằng chứng rồi đánh giá record lỗi qua luồng thích hợp. Khác nữa là xem xét rollback với phụ thuộc, cấu hình và quyền riêng. Không gọi mọi nhánh là “rerun”.

Tài liệu xử lý record lỗi mô tả error DTP đọc dữ liệu từ DTIS theo full update mode và chuyển tới đích liên quan. Chữ full ở đây chỉ ngữ cảnh đọc tập lỗi của luồng đó; không có nghĩa lấy lại toàn bộ nguồn nghiệp vụ hoặc chứng minh snapshot nguồn đầy đủ. Đổi phạm vi đọc làm một quyết định khác cần đối soát riêng. [SAP Help: Handling Data Records with Errors](https://help.sap.com/docs/PRODUCT_ID/c785be6ce177492a825d45527a2a389d/42fbd598481e1a61e10000000a422035.html)

Bài không mô phỏng rollback. Việc Standard aDSO có Write Change Log có thể liên quan khả năng phục hồi request đã activation trong tình huống có tài liệu không được khái quát sang Data Mart sau compression hoặc mọi loại đích. Nếu yêu cầu vượt evidence đang có, giữ HOLD và chuyển hồ sơ đúng owner, không tự chọn một thao tác thật. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

Trong tình huống Standard được tài liệu này mô tả, phải kiểm thêm Activate Request by Request, change log còn dùng được và các request/đích phụ thuộc. Không diễn giải một tùy chọn có tên quen thành quyền xóa hoặc lời hứa phục hồi; Data Mart sau compression không còn cùng khả năng tách riêng request.

## 5. Hợp đồng ERROR-LAB-007-v1

### 5.1. Header, grain và các giả định có chủ ý

| Thuộc tính | Giá trị trong fixture |
|---|---|
| Request/run | SYN-REQ-007 / SYN-RUN-1 |
| Cut | CUT-01, cùng một snapshot tổng hợp |
| Nguồn/client | LAB_A hoặc LAB_B; client 100 |
| Phạm vi chọn | company 1000 hoặc 2000, period 202612 |
| Year/ledger | 2026 / 0L |
| Grain | Một trạng thái dòng chứng từ K, không phải sự kiện delta |
| K | [source, client, company, year, ledger, doc, item], bảy primitive string, không slot khuyết |
| G | Sáu thành phần đầu của K; các item cùng chứng từ được giữ cùng nhau theo chính sách lab |
| Biểu diễn tiền | amountMinor là integer có dấu; VND theo đồng, USD theo cent; không đổi currency |
| Mapping | CC10→SALES; CC20→RETAIL; CC30→OPS; CC40→EXPORT |
| Target check | customer thuộc {C01,C02}; đây là domain tổng hợp, không phải SID SAP |
| Evidence đầu vào | Đủ 16 source line trong manifest, 18 receipt có identity riêng |
| Correction | Chỉ bốn artifact ở mục 7; không có thay đổi hệ thống thật |

Đầu vào không có dữ kiện cho vận hành song song, transaction vật lý, crash recovery hay retention thật. Một hàm không đổi object khi ném lỗi chỉ chứng minh tính bất biến của object đó, không chứng minh SAP xử lý cả request nguyên tử.

### 5.2. Thứ tự phân loại trong oracle

1. Kiểm header/manifest, identity receipt, source line/revision và K trước khi coi packet là hợp lệ.
2. Nhận lại cùng source line/revision/payload là REPLAY; cùng identity nhưng payload khác là lỗi hợp đồng gói, không dùng last wins.
3. Source line ngoài company hoặc period được FILTERED với lý do đầu tiên; không đưa vào nhóm cần sửa.
4. Với dòng trong scope, kiểm amount, currency và mapping costCenter tại LOGIC_TRANSFORM.
5. Kiểm customer tại LOGIC_TARGET_CHECK trên candidate đã tạo.
6. Thu CAUSE theo G. Dòng không có lỗi riêng nhưng chung G có CAUSE được BLOCKED; không sửa raw của nó.
7. Chỉ ACCEPT được đưa vào candidate current. Đối chiếu từng K/payload trước các bucket tiền.

Đây là thứ tự của chương trình học tập, không phải cam kết SAP luôn chạy các check theo đúng thứ tự này. Một dòng có hai lỗi trong bài nhận mã của lỗi gặp trước; sửa lỗi thứ nhất có thể lộ lỗi khác, nên mỗi lần sửa phải xét lại toàn bộ hợp đồng.

### 5.3. Reference table và kiểu dữ liệu

| costCenter | department |
|---|---|
| CC10 | SALES |
| CC20 | RETAIL |
| CC30 | OPS |
| CC40 | EXPORT |

Mã costCenter và customer là primitive string. Không tự trim, uppercase hoặc đổi số sang chuỗi. Currency phải là primitive string VND hoặc USD. Mảng ["VND"] không phải currency hợp lệ dù JavaScript có thể ép nó thành property key VND. Chuỗi oops không được biến thành 0; số 0 quan sát được của L04 phải tồn tại.

## 6. Fixture: tự chốt expected trước khi chạy mã

Các trường chung là client=100, year=2026, ledger=0L, rev=1. K giữ doc/item như chuỗi. Cột amountMinor thể hiện kiểu: số không có dấu ngoặc kép là integer; "oops" là string; ["VND"] là array. Các hàng trong bảng là dữ kiện tổng hợp, không lấy từ hệ thống SAP.

### 6.1. Mười sáu source line gốc

| id | source | company | doc | item | period | costCenter | customer | currency | amountMinor |
|---|---|---|---|---|---|---|---|---|---:|
| L01 | LAB_A | 1000 | 7001 | 001 | 202612 | CC10 | C01 | VND | 100000 |
| L02 | LAB_A | 1000 | 7001 | 002 | 202612 | CC10 | C01 | VND | -20000 |
| L03 | LAB_A | 1000 | 7002 | 001 | 202612 | CC20 | C01 | VND | 50000 |
| L04 | LAB_A | 1000 | 7002 | 002 | 202612 | CC20 | C01 | VND | 0 |
| L05 | LAB_A | 1000 | 7003 | 001 | 202612 | CC40 | C02 | USD | 10000 |
| L06 | LAB_A | 1000 | 7004 | 001 | 202612 | CC30 | C01 | VND | 30000 |
| L07 | LAB_A | 1000 | 7004 | 002 | 202612 | CC30 | C01 | VND | "oops" |
| L08 | LAB_A | 1000 | 7005 | 001 | 202612 | CC99 | C01 | VND | 40000 |
| L09 | LAB_A | 1000 | 7006 | 001 | 202612 | CC40 | C404 | USD | -1500 |
| L10 | LAB_A | 1000 | 7007 | 001 | 202612 | CC10 | C01 | VND | 60000 |
| L11 | LAB_A | 1000 | 7008 | 001 | 202612 | CC30 | C01 | VND | -5000 |
| L12 | LAB_A | 2000 | 7009 | 001 | 202612 | CC20 | C01 | VND | 25000 |
| L13 | LAB_A | 1000 | 7010 | 001 | 202612 | CC30 | C01 | ["VND"] | 10000 |
| L14 | LAB_A | 3000 | 7011 | 001 | 202612 | CC10 | C01 | VND | 999999 |
| L15 | LAB_A | 1000 | 7012 | 001 | 202611 | CC10 | C01 | VND | 888888 |
| L16 | LAB_B | 1000 | 7001 | 001 | 202612 | CC10 | C01 | VND | 7000 |

Receipt RC01–RC16 nhận lần lượt L01–L16. RC17 nhận lại chính L02/rev1 và RC18 nhận lại chính L07/rev1, payload không đổi. Hai receipt này không tạo hai source line mới. L07 nhận lại vẫn là dữ liệu sai cũ; REPLAY không giải quyết lỗi AMOUNT.

Không cộng mọi amountMinor của raw: có dữ liệu sai kiểu và có hai currency, lại có hai dòng ngoài scope. Một tổng số từ cột nguồn chưa được phân loại không phải kiểm soát nghiệp vụ có nghĩa.

### 6.2. Disposition kỳ vọng trước correction

| id | Disposition | Bước/lý do | Root cần giữ |
|---|---|---|---|
| L01 | ACCEPT | OK | Không |
| L02 | ACCEPT | OK | Không |
| L03 | ACCEPT | OK | Không |
| L04 | ACCEPT | OK, tồn tại với amount 0 | Không |
| L05 | ACCEPT | OK | Không |
| L06 | BLOCKED | GROUP_BLOCKED | L07 |
| L07 | CAUSE | LOGIC_TRANSFORM / AMOUNT | L07 |
| L08 | CAUSE | LOGIC_TRANSFORM / LOOKUP | L08 |
| L09 | CAUSE | LOGIC_TARGET_CHECK / TARGET_CUSTOMER | L09 |
| L10 | ACCEPT | OK | Không |
| L11 | ACCEPT | OK | Không |
| L12 | ACCEPT | OK | Không |
| L13 | CAUSE | LOGIC_TRANSFORM / CURRENCY | L13 |
| L14 | FILTERED | FILTER_COMPANY | Không |
| L15 | FILTERED | FILTER_PERIOD | Không |
| L16 | ACCEPT | OK, namespace LAB_B riêng | Không |

Ở mức source line: **16=9 ACCEPT+4 CAUSE+1 BLOCKED+2 FILTERED**. Trong scope: **14=9+4+1**. Ở mức receipt: **18=9 ACCEPT+4 CAUSE+1 BLOCKED+2 FILTERED+2 REPLAY**. Bốn dòng nguyên nhân khác năm dòng trong logicalStack. Không yêu cầu 18 receipt bằng 9 candidate current.

### 6.3. Expected target độc lập và các bucket trước sửa

| id | Department | Customer | Currency | amountMinor |
|---|---|---|---|---:|
| L01 | SALES | C01 | VND | 100000 |
| L02 | SALES | C01 | VND | -20000 |
| L03 | RETAIL | C01 | VND | 50000 |
| L04 | RETAIL | C01 | VND | 0 |
| L05 | EXPORT | C02 | USD | 10000 |
| L10 | SALES | C01 | VND | 60000 |
| L11 | OPS | C01 | VND | -5000 |
| L12 | RETAIL | C01 | VND | 25000 |
| L16 | SALES | C01 | VND | 7000 |

K của từng dòng lấy từ danh tính nguồn đã kê nhưng expected trong oracle được viết thành literal độc lập, không gọi hàm transform để tạo số chuẩn. Payload còn giữ source line/revision và period để kiểm provenance.

| source | company | department | currency | Count trước sửa | Tổng trước sửa | Count sau đủ bốn sửa | Tổng sau đủ bốn sửa |
|---|---|---|---|---:|---:|---:|---:|
| LAB_A | 1000 | SALES | VND | 3 | 140000 | 3 | 140000 |
| LAB_A | 1000 | RETAIL | VND | 2 | 50000 | 2 | 50000 |
| LAB_A | 1000 | OPS | VND | 1 | -5000 | 5 | 90000 |
| LAB_A | 1000 | EXPORT | USD | 1 | 10000 | 2 | 8500 |
| LAB_A | 2000 | RETAIL | VND | 1 | 25000 | 1 | 25000 |
| LAB_B | 1000 | SALES | VND | 1 | 7000 | 1 | 7000 |

VND trước sửa =100000−20000+50000+0+60000−5000+25000+7000=**217000**, tám dòng. USD=**10000 cent**, một dòng. Không gọi 227000 là tổng tiền. Tập ACCEPT khớp số chuẩn trong phạm vi bộ nhớ, nhưng toàn scope vẫn **HOLD_UNRESOLVED** do năm K chưa có trong candidate.

## 7. Đặc tả correction có nguồn gốc, không viết đè raw

### 7.1. Bốn artifact tổng hợp

| Artifact/ticket | Source line | Trường duy nhất được đổi | Old literal | New literal | Căn cứ giả lập |
|---|---|---|---|---|---|
| LAB-C07 / FIX07 | L07 | amountMinor | "oops" | 15000 | Phiếu chứng từ tổng hợp xác nhận số tiền integer |
| LAB-C08 / FIX08 | L08 | costCenter | CC99 | CC30 | Phiếu nguồn tổng hợp xác nhận mã thuộc OPS |
| LAB-C09 / FIX09 | L09 | customer | C404 | C02 | Phiếu nguồn tổng hợp sửa customer tham chiếu |
| LAB-C13 / FIX13 | L13 | currency | ["VND"] | VND | Phiếu giao diện tổng hợp xác nhận primitive string |

Tất cả cùng request SYN-REQ-007, cut CUT-01, fromRev=1, toRev=2. Token LAB-ALLOW-007 chỉ là giá trị fixture để chứng minh hàm từ chối thiếu căn cứ; nó không cấp quyền hệ thống hoặc phê duyệt nghiệp vụ thật. Signature raw trong plan gắn bản sửa với đúng nội dung cũ đã được giao, không phải chữ ký điện tử hoặc bằng chứng pháp lý.

Bản sửa không đổi source/client/company/year/ledger/doc/item, period hay trường ngoài artifact. Bản raw ban đầu vẫn còn nguyên trong object đầu vào. Hàm tạo bản sao và audit correction riêng, sau đó phân loại lại toàn tập snapshot lab. Đây là **phép tính lại candidate**, không phải gọi error DTP, không append toàn bộ snapshot vào target và không chứng minh semantics cập nhật của đích SAP.

L06 không đổi trường nào và vẫn rev1. Nó được ACCEPT khi L07 đã qua các check, vì G không còn CAUSE. Cần giữ liên kết “được giải phóng theo nhóm” khác với “đã sửa raw”. RC18 của lần nhận L07 cũ vẫn thuộc lịch sử trước sửa, không được đổi ngầm thành payload rev2.

### 7.2. Expected sau sửa đầy đủ

Chín target ở mục 6.3 giữ nguyên payload và rev1. Thêm năm target độc lập:

| id | Rev | Department | Customer | Currency | amountMinor | Vì sao xuất hiện |
|---|---:|---|---|---|---:|---|
| L06 | 1 | OPS | C01 | VND | 30000 | Hết nguyên nhân giữ nhóm, raw không sửa |
| L07 | 2 | OPS | C01 | VND | 15000 | Correction amount có artifact |
| L08 | 2 | OPS | C01 | VND | 40000 | Correction costCenter có artifact |
| L09 | 2 | EXPORT | C02 | USD | -1500 | Correction customer qua target check |
| L13 | 2 | OPS | C01 | VND | 10000 | Correction currency đúng kiểu |

VND tăng từ 217000 thêm 30000+15000+40000+10000=**312000**. USD từ 10000 thêm −1500=**8500 cent**, tức 85,00 USD theo scale lab. Có 14 current K gồm 12 VND và 2 USD; logicalStack rỗng vì mọi selected line đều ACCEPT, không phải vì gọi lệnh xóa lỗi.

Nếu chỉ áp ba artifact L07/L08/L09, candidate có 13 K, VND 302000 và USD 8500 cent, vẫn còn L13 nên HOLD. Tập số này là ca riêng, không cộng với kết quả 14 K. Replay cả bốn correction đúng artifact sau khi đã áp không tạo thêm bản sửa hoặc candidate; trong oracle, applied 0/replayed 4 và fingerprint state/audit không đổi.

### 7.3. Những phản chứng bắt buộc

- Bù trừ L01+100 và L02−100 giữ nguyên tất cả tổng nhóm nhưng sai hai payload.
- Bỏ L04 zero giữ nguyên tiền nhưng thiếu một K và sai count nhóm RETAIL.
- Đổi K của một dòng zero sang item khác giữ count và tiền nhưng có missing/extra.
- Nhân đôi L04 giữ tiền nhưng sai multiplicity; không dùng Set để che bản trùng trước khi kiểm.
- Đổi department của L12 vẫn giữ VND nhưng sai nhóm và payload.
- Xóa logicalStack khỏi object xuất ra không được làm scope thành PASS nếu disposition vẫn còn CAUSE/BLOCKED.
- Sửa source line ngoài danh sách artifact, đổi period hoặc gắn raw signature của dòng khác phải bị chặn trước khi state đổi.

## 8. Oracle xác định chỉ chạy trong bộ nhớ

Đoạn JavaScript sau tự chứa dữ liệu, expected độc lập và phép thử. Nó không import thư viện, không đọc/ghi file, không mạng, không SAP, không lệnh hệ thống. Các error code là mã riêng của lab. Các hàm xử lý packet và correction đều trả object mới; snapshot gốc và plan được so trước/sau.

```javascript
"use strict";
const copy=x=>structuredClone(x);
const sig=x=>JSON.stringify(x);
const fail=c=>{throw new Error(c);};
let checks=0;
function ok(v,label){if(!v)throw new Error("CHECK:"+label);checks++;}
const same=(a,b)=>sig(a)===sig(b);
const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
const request="SYN-REQ-007",cut="CUT-01";
const ids=["L01","L02","L03","L04","L05","L06","L07","L08",
           "L09","L10","L11","L12","L13","L14","L15","L16"];
function raw(id,source,company,doc,item,period,cc,customer,currency,amountMinor){
  return {id,rev:1,key:[source,"100",company,"2026","0L",doc,item],
          period,costCenter:cc,customer,currency,amountMinor};
}
const source=[
 raw("L01","LAB_A","1000","7001","001","202612","CC10","C01","VND",100000),
 raw("L02","LAB_A","1000","7001","002","202612","CC10","C01","VND",-20000),
 raw("L03","LAB_A","1000","7002","001","202612","CC20","C01","VND",50000),
 raw("L04","LAB_A","1000","7002","002","202612","CC20","C01","VND",0),
 raw("L05","LAB_A","1000","7003","001","202612","CC40","C02","USD",10000),
 raw("L06","LAB_A","1000","7004","001","202612","CC30","C01","VND",30000),
 raw("L07","LAB_A","1000","7004","002","202612","CC30","C01","VND","oops"),
 raw("L08","LAB_A","1000","7005","001","202612","CC99","C01","VND",40000),
 raw("L09","LAB_A","1000","7006","001","202612","CC40","C404","USD",-1500),
 raw("L10","LAB_A","1000","7007","001","202612","CC10","C01","VND",60000),
 raw("L11","LAB_A","1000","7008","001","202612","CC30","C01","VND",-5000),
 raw("L12","LAB_A","2000","7009","001","202612","CC20","C01","VND",25000),
 raw("L13","LAB_A","1000","7010","001","202612","CC30","C01",["VND"],10000),
 raw("L14","LAB_A","3000","7011","001","202612","CC10","C01","VND",999999),
 raw("L15","LAB_A","1000","7012","001","202611","CC10","C01","VND",888888),
 raw("L16","LAB_B","1000","7001","001","202612","CC10","C01","VND",7000)
];
const reference=[
 ["CC10","SALES"],["CC20","RETAIL"],["CC30","OPS"],["CC40","EXPORT"]
];
const packet={
 request,cut,manifest:copy(ids),receiptCount:18,
 receipts:[...source,source[1],source[6]].map((row,i)=>({
   receipt:"RC"+String(i+1).padStart(2,"0"),row:copy(row)
 }))
};
function validEnvelope(r){
  if(!r||typeof r!=="object"||Array.isArray(r)||
     typeof r.id!=="string"||!/^L\d{2}$/.test(r.id)||
     !Number.isSafeInteger(r.rev)||r.rev<1||r.rev>2)fail("ROW_ID");
  if(!Array.isArray(r.key)||r.key.length!==7||
     ![0,1,2,3,4,5,6].every(i=>own(r.key,i)&&
       typeof r.key[i]==="string"&&r.key[i].length>0))fail("KEY");
  if(!["LAB_A","LAB_B"].includes(r.key[0])||r.key[1]!=="100"||
     r.key[3]!=="2026"||r.key[4]!=="0L"||
     !/^\d{4}$/.test(r.key[2])||!/^\d{4}$/.test(r.key[5])||
     !/^\d{3}$/.test(r.key[6]))fail("KEY_DOMAIN");
  if(typeof r.period!=="string"||!/^\d{6}$/.test(r.period))fail("PERIOD");
}
function receive(p){
  if(p.request!==request||p.cut!==cut)fail("HEADER");
  if(!Array.isArray(p.manifest)||!same([...p.manifest].sort(),ids)||
     p.receiptCount!==18||!Array.isArray(p.receipts)||
     p.receipts.length!==p.receiptCount)fail("MANIFEST");
  const seenReceipt=new Set(),lines=new Map();let replay=0;
  for(const x of p.receipts){
    if(typeof x.receipt!=="string"||seenReceipt.has(x.receipt))fail("RECEIPT");
    seenReceipt.add(x.receipt);validEnvelope(x.row);
    const prev=lines.get(x.row.id);
    if(prev){if(!same(prev,x.row))fail("SOURCE_LINE_CONFLICT");replay++;}
    else lines.set(x.row.id,copy(x.row));
  }
  if(!same([...lines.keys()].sort(),ids))fail("COVERAGE");
  return {rows:[...lines.values()],receipts:p.receipts.length,replay};
}
function mapReference(ref){
  if(!Array.isArray(ref))fail("REFERENCE");
  const m=new Map();
  for(const pair of ref){
    if(!Array.isArray(pair)||pair.length!==2||
       ![0,1].every(i=>own(pair,i)&&typeof pair[i]==="string")||
       m.has(pair[0]))fail("REFERENCE");
    m.set(pair[0],pair[1]);
  }
  if(m.size!==4||![...m.values()].every(d=>
    ["SALES","RETAIL","OPS","EXPORT"].includes(d)))fail("REFERENCE");
  return m;
}
const K=r=>sig(r.key),G=r=>sig(r.key.slice(0,6));
function transform(r,ref){
  if(!Number.isSafeInteger(r.amountMinor)||
     Math.abs(r.amountMinor)>1000000000)return {reason:"AMOUNT"};
  if(typeof r.currency!=="string"||
     !["VND","USD"].includes(r.currency))return {reason:"CURRENCY"};
  if(typeof r.costCenter!=="string"||!ref.has(r.costCenter))
    return {reason:"LOOKUP"};
  return {target:{id:r.id,rev:r.rev,key:copy(r.key),period:r.period,
    department:ref.get(r.costCenter),customer:r.customer,
    currency:r.currency,amountMinor:r.amountMinor}};
}
function evaluate(rows,refRows=reference){
  const ref=mapReference(refRows),seenIds=new Set(),seenKeys=new Set();
  const staged=[],roots=new Map();
  for(const r of rows){
    validEnvelope(r);
    if(seenIds.has(r.id)||seenKeys.has(K(r)))fail("DUPLICATE_SOURCE");
    seenIds.add(r.id);seenKeys.add(K(r));
    let d={id:r.id,state:"ACCEPT",stage:"DONE",reason:"OK",roots:[]};
    if(!["1000","2000"].includes(r.key[2])){
      staged.push({...d,state:"FILTERED",stage:"SELECTION",reason:"FILTER_COMPANY"});
      continue;
    }
    if(r.period!=="202612"){
      staged.push({...d,state:"FILTERED",stage:"SELECTION",reason:"FILTER_PERIOD"});
      continue;
    }
    const t=transform(r,ref);let cause;
    if(t.reason)cause={stage:"LOGIC_TRANSFORM",reason:t.reason};
    else if(typeof t.target.customer!=="string"||
      !["C01","C02"].includes(t.target.customer))
      cause={stage:"LOGIC_TARGET_CHECK",reason:"TARGET_CUSTOMER"};
    if(cause){
      d={...d,...cause,state:"CAUSE",roots:[r.id]};
      const list=roots.get(G(r))||[];list.push(r.id);roots.set(G(r),list);
    }
    staged.push({...d,group:G(r),target:t.target});
  }
  const dispositions=staged.map(d=>{
    if(d.state==="ACCEPT"&&roots.has(d.group))return {
      id:d.id,state:"BLOCKED",stage:"GROUP",reason:"GROUP_BLOCKED",
      roots:copy(roots.get(d.group))};
    return {id:d.id,state:d.state,stage:d.stage,reason:d.reason,roots:d.roots};
  });
  const acceptedIds=new Set(dispositions.filter(d=>d.state==="ACCEPT").map(d=>d.id));
  const current=staged.filter(d=>acceptedIds.has(d.id)).map(d=>d.target);
  const logicalStack=dispositions.filter(d=>["CAUSE","BLOCKED"].includes(d.state));
  return {dispositions,current,logicalStack};
}
function readiness(result,policy){
  if(!["STOP","RED_LOG","GREEN_LOG"].includes(policy))fail("POLICY");
  const pending=result.dispositions.filter(d=>["CAUSE","BLOCKED"].includes(d.state)).length;
  return {technicalLabel:pending?(policy==="GREEN_LOG"?"SUCCESS":
      policy==="RED_LOG"?"FAILED":"CANCELLED"):"SUCCESS",
    eligibleCandidateCount:policy==="STOP"&&pending?0:result.current.length,
    pending,scope:pending?"HOLD_UNRESOLVED":"PASS_LOGIC_SCOPE",
    sapRuntime:"NOT_EXECUTED",reporting:"NOT_VERIFIED"};
}
function totals(rows){
  const out={};
  for(const r of rows){
    const b=out[r.currency]||(out[r.currency]={count:0,sum:0});
    b.count++;b.sum+=r.amountMinor;
  }
  return Object.fromEntries(Object.entries(out).sort());
}
function buckets(rows){
  const out={};
  for(const r of rows){
    const k=[r.key[0],r.key[2],r.department,r.currency].join("/");
    const b=out[k]||(out[k]={count:0,sum:0});b.count++;b.sum+=r.amountMinor;
  }
  return Object.fromEntries(Object.entries(out).sort());
}
function ordered(rows){return [...rows].sort((a,b)=>K(a).localeCompare(K(b)));}
function diff(actual,expected){
  const a=new Map(),e=new Map(),duplicate=[];
  for(const r of actual){if(a.has(K(r)))duplicate.push(K(r));else a.set(K(r),r);}
  for(const r of expected){if(e.has(K(r)))fail("EXPECTED_DUPLICATE");e.set(K(r),r);}
  return {
    missing:[...e.keys()].filter(k=>!a.has(k)),
    extra:[...a.keys()].filter(k=>!e.has(k)),
    changed:[...e.keys()].filter(k=>a.has(k)&&!same(a.get(k),e.get(k))),
    duplicate
  };
}
function exact(actual,expected){
  const d=diff(actual,expected);
  if(Object.values(d).some(x=>x.length))fail("DIFF");
  return true;
}
// Expected literals below are independent of transform/evaluate.
function target(id,rev,source,company,doc,item,department,customer,currency,amountMinor){
  return {id,rev,key:[source,"100",company,"2026","0L",doc,item],
    period:"202612",department,customer,currency,amountMinor};
}
const expected0=[
 target("L01",1,"LAB_A","1000","7001","001","SALES","C01","VND",100000),
 target("L02",1,"LAB_A","1000","7001","002","SALES","C01","VND",-20000),
 target("L03",1,"LAB_A","1000","7002","001","RETAIL","C01","VND",50000),
 target("L04",1,"LAB_A","1000","7002","002","RETAIL","C01","VND",0),
 target("L05",1,"LAB_A","1000","7003","001","EXPORT","C02","USD",10000),
 target("L10",1,"LAB_A","1000","7007","001","SALES","C01","VND",60000),
 target("L11",1,"LAB_A","1000","7008","001","OPS","C01","VND",-5000),
 target("L12",1,"LAB_A","2000","7009","001","RETAIL","C01","VND",25000),
 target("L16",1,"LAB_B","1000","7001","001","SALES","C01","VND",7000)
];
const expected1=[...copy(expected0),
 target("L06",1,"LAB_A","1000","7004","001","OPS","C01","VND",30000),
 target("L07",2,"LAB_A","1000","7004","002","OPS","C01","VND",15000),
 target("L08",2,"LAB_A","1000","7005","001","OPS","C01","VND",40000),
 target("L09",2,"LAB_A","1000","7006","001","EXPORT","C02","USD",-1500),
 target("L13",2,"LAB_A","1000","7010","001","OPS","C01","VND",10000)
];
const expectedDisposition=[
 ["L01","ACCEPT","DONE","OK",[]],["L02","ACCEPT","DONE","OK",[]],
 ["L03","ACCEPT","DONE","OK",[]],["L04","ACCEPT","DONE","OK",[]],
 ["L05","ACCEPT","DONE","OK",[]],
 ["L06","BLOCKED","GROUP","GROUP_BLOCKED",["L07"]],
 ["L07","CAUSE","LOGIC_TRANSFORM","AMOUNT",["L07"]],
 ["L08","CAUSE","LOGIC_TRANSFORM","LOOKUP",["L08"]],
 ["L09","CAUSE","LOGIC_TARGET_CHECK","TARGET_CUSTOMER",["L09"]],
 ["L10","ACCEPT","DONE","OK",[]],["L11","ACCEPT","DONE","OK",[]],
 ["L12","ACCEPT","DONE","OK",[]],
 ["L13","CAUSE","LOGIC_TRANSFORM","CURRENCY",["L13"]],
 ["L14","FILTERED","SELECTION","FILTER_COMPANY",[]],
 ["L15","FILTERED","SELECTION","FILTER_PERIOD",[]],
 ["L16","ACCEPT","DONE","OK",[]]
];
const bucket0={
 "LAB_A/1000/EXPORT/USD":{count:1,sum:10000},
 "LAB_A/1000/OPS/VND":{count:1,sum:-5000},
 "LAB_A/1000/RETAIL/VND":{count:2,sum:50000},
 "LAB_A/1000/SALES/VND":{count:3,sum:140000},
 "LAB_A/2000/RETAIL/VND":{count:1,sum:25000},
 "LAB_B/1000/SALES/VND":{count:1,sum:7000}
};
const bucket1={...copy(bucket0),
 "LAB_A/1000/EXPORT/USD":{count:2,sum:8500},
 "LAB_A/1000/OPS/VND":{count:5,sum:90000}
};
const sortedObject=o=>Object.fromEntries(Object.entries(o).sort());
const specs={
 L07:{ticket:"FIX07",artifact:"LAB-C07",field:"amountMinor",old:"oops",value:15000},
 L08:{ticket:"FIX08",artifact:"LAB-C08",field:"costCenter",old:"CC99",value:"CC30"},
 L09:{ticket:"FIX09",artifact:"LAB-C09",field:"customer",old:"C404",value:"C02"},
 L13:{ticket:"FIX13",artifact:"LAB-C13",field:"currency",old:["VND"],value:"VND"}
};
const plan=["L07","L08","L09","L13"].map(id=>({
 id,ticket:specs[id].ticket,artifact:specs[id].artifact,request,cut,
 fromRev:1,toRev:2,field:specs[id].field,
 baseSignature:sig(source.find(r=>r.id===id)),value:copy(specs[id].value)
}));
const permission={token:"LAB-ALLOW-007",purpose:"FIX_4_FIELDS",request,cut};
function correct(state,proposals,permit){
  if(!same(permit,permission))fail("AUTHORIZATION");
  if(!Array.isArray(proposals))fail("PLAN");
  const out=copy(state),seen=new Set();let applied=0,replayed=0;
  for(const p of proposals){
    const s=specs[p.id];
    if(!s||seen.has(p.id))fail("PLAN");seen.add(p.id);
    if(p.ticket!==s.ticket||p.artifact!==s.artifact||p.request!==request||
       p.cut!==cut||p.fromRev!==1||p.toRev!==2||p.field!==s.field||
       !same(p.value,s.value))fail("PROVENANCE");
    const prior=out.audit.find(a=>a.ticket===p.ticket);
    if(prior){if(prior.proposal!==sig(p))fail("CORRECTION_CONFLICT");replayed++;continue;}
    const r=out.rows.find(x=>x.id===p.id);
    if(!r||r.rev!==p.fromRev||sig(r)!==p.baseSignature||
       !same(r[s.field],s.old))fail("RAW_BINDING");
    const original=copy(r);
    r[p.field]=copy(p.value);r.rev=p.toRev;
    out.audit.push({ticket:p.ticket,id:p.id,artifact:p.artifact,request,cut,
      field:p.field,fromRev:p.fromRev,toRev:p.toRev,
      oldValue:copy(original[p.field]),newValue:copy(p.value),proposal:sig(p)});
    applied++;
  }
  return {state:out,applied,replayed};
}
const inputBefore=sig({source,packet,reference,plan,permission});
const received=receive(packet),initial=evaluate(received.rows);
const state0={rows:copy(received.rows),audit:[]};
ok(received.receipts===18&&received.rows.length===16&&received.replay===2,"receipt counts");
ok(same(initial.dispositions.map(d=>[d.id,d.state,d.stage,d.reason,d.roots]),
  expectedDisposition),"all dispositions");
ok(exact(initial.current,expected0),"initial exact");
ok(same(totals(initial.current),{USD:{count:1,sum:10000},VND:{count:8,sum:217000}}),"initial money");
ok(same(buckets(initial.current),bucket0),"initial groups");
ok(initial.logicalStack.length===5&&initial.logicalStack.filter(d=>d.state==="CAUSE").length===4,"cause vs stack");
ok(same(initial.logicalStack.find(d=>d.id==="L06").roots,["L07"]),"blocked root");
const fixed=correct(state0,plan,permission),final=evaluate(fixed.state.rows);
ok(fixed.applied===4&&fixed.replayed===0&&fixed.state.audit.length===4,"four corrections");
ok(exact(final.current,expected1),"final exact");
ok(same(totals(final.current),{USD:{count:2,sum:8500},VND:{count:12,sum:312000}}),"final money");
ok(same(buckets(final.current),sortedObject(bucket1)),"final groups");
ok(final.logicalStack.length===0&&final.dispositions.filter(d=>d.state==="ACCEPT").length===14,"final disposition");
ok(same(fixed.state.rows.find(r=>r.id==="L06"),source.find(r=>r.id==="L06")),"blocked raw unchanged");
const replay=correct(fixed.state,plan,permission);
ok(replay.applied===0&&replay.replayed===4,"correction replay count");
ok(same(replay.state,fixed.state),"correction replay unchanged");
const partial=correct(state0,plan.slice(0,3),permission),partialResult=evaluate(partial.state.rows);
ok(partialResult.current.length===13&&same(totals(partialResult.current),
  {USD:{count:2,sum:8500},VND:{count:11,sum:302000}}),"three correction controls");
ok(readiness(partialResult,"GREEN_LOG").scope==="HOLD_UNRESOLVED","partial hold");
ok(readiness(initial,"GREEN_LOG").technicalLabel==="SUCCESS"&&
   readiness(initial,"GREEN_LOG").scope==="HOLD_UNRESOLVED","green not completeness");
ok(readiness(initial,"RED_LOG").technicalLabel==="FAILED"&&
   readiness(initial,"RED_LOG").pending===5,"red with valid candidate");
ok(readiness(initial,"STOP").eligibleCandidateCount===0,"stop alternative");
ok(readiness(final,"GREEN_LOG").scope==="PASS_LOGIC_SCOPE"&&
   readiness(final,"GREEN_LOG").reporting==="NOT_VERIFIED","logical not SAP release");
ok(same({source,packet,reference,plan,permission},JSON.parse(inputBefore)),"all inputs unchanged");
function rejected(label,input,fn,expectedCode){
  const before=sig(input);let code="NO_ERROR";
  try{fn(input);}catch(e){code=e.message;}
  ok(code===expectedCode,label+" code");ok(sig(input)===before,label+" unchanged");
}
let x=copy(packet);x.cut="OTHER";
rejected("N01 header",x,receive,"HEADER");
x=copy(packet);x.receipts.pop();
rejected("N02 missing receipt",x,receive,"MANIFEST");
x=copy(packet);x.receipts[17].receipt="RC01";
rejected("N03 duplicate receipt",x,receive,"RECEIPT");
x=copy(packet);x.receipts[16].row.amountMinor=-19999;
rejected("N04 conflicting replay",x,receive,"SOURCE_LINE_CONFLICT");
x=copy(packet);delete x.receipts[0].row.key[3];
rejected("N05 sparse key",x,receive,"KEY");
x=copy(packet);x.receipts[0].row.key[6]=1;
rejected("N06 numeric item",x,receive,"KEY");
x=copy(packet);x.receipts[0].row.key[1]="200";
rejected("N07 scope namespace",x,receive,"KEY_DOMAIN");
x=copy(reference);x.push(["CC10","OPS"]);
rejected("N08 ambiguous lookup",x,r=>evaluate(received.rows,r),"REFERENCE");
x=copy(received.rows);x.push(copy(x[3]));
rejected("N09 duplicate source",x,evaluate,"DUPLICATE_SOURCE");
rejected("N10 no permission",state0,s=>correct(s,plan,{token:"GUESS"}),"AUTHORIZATION");
x=copy(plan);x[0].field="period";x[0].value="202611";
rejected("N11 wrong field",x,p=>correct(state0,p,permission),"PROVENANCE");
x=copy(plan);x[0].baseSignature=plan[1].baseSignature;
rejected("N12 wrong raw",x,p=>correct(state0,p,permission),"RAW_BINDING");
x=copy(plan);x[0].id="L06";
rejected("N13 blocked row not correction",x,p=>correct(state0,p,permission),"PLAN");
x=copy(plan);x.push(copy(x[0]));
rejected("N14 duplicate plan",x,p=>correct(state0,p,permission),"PLAN");
const stateBefore=sig(state0);x=copy(plan);x[3].artifact="UNKNOWN";
rejected("N15 late batch error",x,p=>correct(state0,p,permission),"PROVENANCE");
ok(sig(state0)===stateBefore,"failed batch leaves original state");
x=copy(plan);x[0].baseSignature="DIFFERENT";
rejected("N16 correction conflict",x,p=>correct(fixed.state,p,permission),"CORRECTION_CONFLICT");
x=copy(expected1);x.find(r=>r.id==="L01").amountMinor+=100;
x.find(r=>r.id==="L02").amountMinor-=100;
ok(same(totals(x),totals(expected1))&&same(buckets(x),buckets(expected1)),"offset hides in all sums");
ok(diff(x,expected1).changed.length===2,"offset detected by payload");
rejected("N17 offset",x,a=>exact(a,expected1),"DIFF");
x=copy(expected1).filter(r=>r.id!=="L04");
ok(totals(x).VND.sum===312000,"missing zero keeps money");
rejected("N18 missing zero",x,a=>exact(a,expected1),"DIFF");
x=copy(expected1);x.find(r=>r.id==="L04").key[6]="999";
ok(same(totals(x),totals(expected1))&&x.length===14,"substituted zero keeps count");
ok(diff(x,expected1).missing.length===1&&diff(x,expected1).extra.length===1,"substituted identity diff");
rejected("N19 substituted key",x,a=>exact(a,expected1),"DIFF");
x=copy(expected1);x.push(copy(x.find(r=>r.id==="L04")));
ok(totals(x).VND.sum===312000&&diff(x,expected1).duplicate.length===1,"duplicate zero");
rejected("N20 duplicate output",x,a=>exact(a,expected1),"DIFF");
x=copy(expected1);x.find(r=>r.id==="L12").department="SALES";
ok(same(totals(x),totals(expected1))&&!same(buckets(x),buckets(expected1)),"wrong group keeps money");
rejected("N21 wrong department",x,a=>exact(a,expected1),"DIFF");
x=copy(initial);x.logicalStack=[];
ok(readiness(x,"GREEN_LOG").scope==="HOLD_UNRESOLVED","deleting list cannot clear disposition");
ok(same(state0,{rows:received.rows,audit:[]}),"baseline remains original");
console.log("PASS",checks,"checks; initial9/current14; four causes/five pending;",
  "VND217000->312000; USD10000->8500cent; SAP NOT_EXECUTED");
```

### 8.1. Cách đọc kết quả

Các phép thử không chỉ kiểm một tổng. expectedDisposition quy định cả state, stage, reason và roots cho 16 source line. expected0/expected1 quy định đầy đủ K, revision, kỳ, department, customer, currency và số tiền. diff không gộp K trước khi phát hiện duplicate; nó tách missing, extra, changed và duplicate.

N01–N09 là lỗi hợp đồng đầu vào hoặc tham chiếu; chúng không phải bốn dòng CAUSE trong bảng nghiệp vụ. N10–N16 kiểm cổng artifact/quyền giả lập và tính bất biến khi plan sai. N17–N21 là phản chứng đối soát trên candidate sai. Không cộng số test âm vào số pending của request.

Khi bỏ guard primitive string của currency, L13 có thể bị xử lý sai trong một implementation khác có ép kiểu; khi dùng key.every mà không kiểm own index, array khuyết cũng có thể lọt. Oracle kiểm bảy vị trí key tường minh và không cho phép currency array, nhưng đó là kiểm object JavaScript của lab, không phải báo cáo lỗ hổng SAP.

### 8.2. Giới hạn còn lại

- Chỉ có một snapshot trạng thái hiện tại, không mô phỏng ODP/delta queue, RECORDMODE hoặc target activation.
- Không mô phỏng thứ tự package song song, semantic grouping thực, transaction hay khả năng rollback.
- Header complete là hợp đồng fixture có manifest được cấp; nó không chứng minh nguồn thật đã cung cấp toàn bộ partition.
- Signature bằng JSON nhằm so object xác định trong bài, không dùng làm chữ ký an toàn hoặc cơ chế chống giả mạo.
- Không đo retention, phân quyền DTIS, SLA, quy mô lớn, overflow kiểu SAP, locale hay chuyển đổi tiền tệ.
- Không xác nhận sửa costCenter/customer là lựa chọn nghiệp vụ đúng ngoài bốn artifact tổng hợp đã cấp.
- Các nhãn STOP/RED_LOG/GREEN_LOG là nhãn quyết định lab, không phải bản sao đầy đủ field hoặc status machine của SAP.
- reporting=NOT_VERIFIED được giữ ngay cả khi mọi selected line ACCEPT; phần chứng minh này chưa phải phát hành báo cáo thật.

## 9. Sản phẩm mẫu: hồ sơ bàn giao ERROR-LAB-007-v1

### 9.1. Bản ghi kết luận trước correction

| Hạng mục | Evidence trong ERROR-LAB-007-v1 | Kết luận được phép |
|---|---|---|
| Identity | SYN-REQ-007/SYN-RUN-1, CUT-01, manifest L01–L16 | Đúng phạm vi fixture; không phải ID SAP |
| Receipt | RC01–RC18; hai payload nhận lại không đổi | 18 receipt, 16 source line, 2 REPLAY |
| Lựa chọn | company 1000/2000 và period 202612 | L14/L15 FILTERED đúng lý do, không sửa để nhập scope |
| Transformation | L07 AMOUNT; L08 LOOKUP; L13 CURRENCY | Ba nguyên nhân ở bước logic biến đổi |
| Target check | L09 TARGET_CUSTOMER | Một nguyên nhân ở bước kiểm target logic |
| Group | L06 giữ theo G với root L07 | Một BLOCKED, không gán lỗi AMOUNT cho L06 |
| Candidate | Chín K/payload khớp expected0 | PASS candidate trong bộ nhớ, không phải target đã ghi |
| Tiền/nhóm | VND 217000, USD 10000 cent; sáu bucket | Chỉ so trong đơn vị/phạm vi tương ứng |
| Toàn scope | selected 14, pending 5 | HOLD_UNRESOLVED kể cả technicalLabel=SUCCESS |
| Hệ thống thật | Runtime/quyền/load/reporting không thực hiện | Chưa thể tuyên bố phát hành hoặc sửa lỗi SAP |

Một lời bàn giao “9 records loaded, green” thiếu source count, filter, lỗi và đối tượng pending. Một lời bàn giao “5 errors” cũng thiếu loại: ở đây chỉ bốn dòng nguyên nhân; dòng thứ năm được giữ để bảo toàn chứng từ. Cả hai cách nói đều có thể dẫn tới hành động sai.

### 9.2. Bản ghi sau correction không được xóa lịch sử trước đó

Sau bốn correction, hồ sơ cần ghi plan version, bốn artifact, từ rev1 đến rev2, raw binding và field được sửa. Kết quả tính lại là 14 candidate, VND 312000 và USD 8500 cent, sáu bucket đúng count/sum, toàn dòng khớp expected1.

L06 được giải phóng vẫn rev1. Hai REPLAY của nguồn ban đầu vẫn là RC17/RC18; bốn replay correction nếu thử riêng là loại replay của plan, không biến thành sáu receipt đầu vào mới. Đối chiếu các loại số đếm theo đúng artifact thay vì tìm một tổng count chung.

Một mẫu phát biểu ngắn có thể là:

```text
ERROR-LAB-007-v1 / SYN-REQ-007 / CUT-01, dữ liệu tổng hợp.
Đầu vào 18 receipts, 16 source lines; 2 REPLAY, 2 FILTERED.
Trước sửa: 9 ACCEPT, 4 CAUSE, 1 BLOCKED; HOLD pending 5.
L06 blocked theo G, L07 là root; không sửa raw L06.
Plan FIX07/FIX08/FIX09/FIX13 gắn bốn artifact tổng hợp.
Chỉ đổi amountMinor/costCenter/customer/currency đúng dòng.
Sau tính lại: 14 current K; VND 312000/USD 8500 cent, sáu bucket.
Full-row diff missing/extra/changed/duplicate đều 0.
Replay plan: applied 0/replayed 4, state/audit không đổi trong oracle.
PASS_LOGIC_SCOPE; reporting và SAP runtime/quyền vẫn NOT_VERIFIED.
```

Mẫu này không gửi cho hệ thống và không phải yêu cầu ai thao tác. Trong công việc thật, một bản sửa nguồn, bản sửa tham chiếu, thao tác error DTP và chấp thuận báo cáo là những phê duyệt riêng cần tuân theo phạm vi người dùng đã cho phép.

### 9.3. Định vị sai lệch theo biên đầu tiên

Nếu raw manifest thiếu L12, không chuyển ngay sang sửa Transformation: lỗi đầy đủ nằm trước bước biến đổi trong hồ sơ đang có. Nếu raw có L08=CC99 nhưng candidate đổi thành OPS bằng default không có artifact, biên đầu tiên mất bằng chứng là mapping. Nếu candidate đã đúng nhưng current đọc tại đích thiếu L04, cần evidence biên cập nhật hoặc phạm vi đọc đích, không mặc định lỗi nguồn.

Nếu phần xuất báo cáo đã tổng hợp chỉ còn sáu bucket, không đòi sáu dòng bằng 14 K chi tiết. Cần định nghĩa riêng phép tổng hợp và kiểm từng bucket. Tuy nhiên sáu bucket đúng cũng không thay được full-row check: L01+100/L02−100 vẫn qua mọi bucket mà sai chi tiết.

Một người xem không có quyền thấy một phần công ty có thể nhận tập khác với scope đối soát kỹ thuật. Không tự mở quyền để ép hai tập bằng nhau. Giữ phạm vi người xem trong evidence và chỉ so hai tập được phép cùng scope.

### 9.4. Quyết định thiết kế đã điền và lý do

Hồ sơ này xét cùng snapshot CUT-01 và đúng manifest L01–L16. Chủ thể giả lập là nhóm rà thiết kế; chưa có phê duyệt thao tác hệ thống hoặc phát hành. Đầu ra gồm bảng trước sửa ở mục 9.1, chuỗi correction ở mục 7 và biên bản hoàn chỉnh ở mục 9.2, kèm quyết định dưới đây:

| Cổng hồ sơ | Quyết định đã điền | Bằng chứng và giới hạn |
|---|---|---|
| Chính sách lỗi trên giấy | Dùng RED_LOG để phân tích phần hợp lệ, không kết luận reporting đã mở | Trước sửa có 9 candidate và 5 pending; đây là nhãn lab, applicability SAP còn thiếu |
| Phạm vi chốt kỳ | HOLD_UNRESOLVED trước sửa và ở nhánh chỉ ba artifact | 14 selected K nhưng ban đầu chỉ 9; nhánh ba sửa chỉ 13 và còn L13 |
| Phạm vi sửa | Chỉ FIX07/08/09/13, đúng bốn field đã kê, raw binding và rev1→rev2 | Không đổi K/period, không sửa L06, không đưa L14/L15 vào scope |
| Nghiệm thu logic sau sửa | PASS_LOGIC_SCOPE cho snapshot tính lại với đủ bốn artifact | 14 K, sáu bucket, VND312000 và USD8500-cent; full-row diff đều 0 |
| Quyền và triển khai thật | CHƯA XÁC MINH; không thực thi, không phát hành | Token lab không cấp quyền; reporting/runtime vẫn NOT_VERIFIED |

Năm lựa chọn thiết kế có lý do riêng:

1. **Tách nguyên nhân khỏi ảnh hưởng.** L06 hợp lệ nhưng chịu ràng buộc nhóm; root L07 cho biết sửa chỗ nào, tránh tạo thêm một bản sửa amount30000 không có căn cứ.
2. **Giữ phạm vi độc lập với màu.** GREEN_LOG có thể SUCCESS mà vẫn thiếu năm K trong fixture; cần cổng scope riêng để người nhận không dùng tập tạm như toàn kỳ.
3. **Ràng buộc bản sửa với raw và field.** FIX09 chỉ đổi customer của L09 sang C02, không được đổi tiền−1500 hoặc K. Artifact và signature giúp kiểm đúng bản nội dung cũ; chúng không là chữ ký bảo mật.
4. **Đặt expected ngoài phép tính lại.** Bảng target và sáu bucket là chuẩn độc lập; full-row diff bắt sai bù trừ L01/L02 mà mọi tổng nhóm bỏ sót, còn multiplicity bắt trùng zero.
5. **Giữ lịch sử nhưng không cộng lại hiệu ứng.** RC17/RC18 vẫn là receipt cũ; replay plan không thêm audit hoặc current. Cách đếm này ngăn lấy một run mới hay lần gửi lại làm lý do cộng chứng từ lần nữa.

### 9.5. Nhánh ngoại lệ và tiêu chí Given–When–Then

Nếu thiếu FIX13, biên bản giữ HOLD với 13 K/VND302000/USD8500-cent và L13 chưa được chấp nhận, không hạ scope cho khớp. Nếu proposal cuối mang artifact sai, từ chối cả kết quả hàm và kiểm state0 không đổi; không dùng bản sao nửa batch làm candidate đã đạt. Nếu evidence chỉ còn request green và stack trống mà thiếu disposition/manifest, chuyển HOLD_EVIDENCE thay vì suy pending bằng zero.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Đủ18 receipt và manifest16 line đúng CUT-01 | Nhận và phân loại bản gốc | 16=9 ACCEPT+4 CAUSE+1 BLOCKED+2 FILTERED; 18 thêm2 REPLAY, từng ID/reason/root khớp bảng |
| AC2 | L06 và L07 cùng G, L07 amount là chuỗi oops | Kiểm root và candidate | L07 CAUSE/AMOUNT; L06 BLOCKED root L07, raw amount30000 không bị sửa |
| AC3 | Có bốn proposal đúng artifact/raw binding và permission literal | Tính lại trên bản sao rồi đối chiếu | 14 K, VND12 dòng/312000 và USD2 dòng/8500-cent; sáu bucket và mọi payload đúng expected1 |
| AC4 | Nhánh chỉ FIX07/08/09 hoặc GREEN_LOG ban đầu | Đánh giá readiness | Lần lượt pending1 hoặc5; cả hai HOLD_UNRESOLVED, không gọi là toàn scope đủ |
| AC5 | Candidate bù trừ L01/L02 hoặc bỏ L04 zero | So full-row và multiplicity trước tổng | FAIL changed2 hoặc missing1 dù tiền vẫn khớp; expected không bị đổi theo candidate |
| AC6 | Đã áp đủ bốn sửa rồi nhận lại cùng plan; nhánh riêng artifact cuối sai | Kiểm replay và lỗi batch | Replay applied0/replayed4, state/audit bất biến; plan sai bị PROVENANCE và state0 không đổi, không suy bảo đảm transaction SAP |

## Lỗi thường gặp và cách sửa

| Lối làm sai | Dấu hiệu/hậu quả trong case | Cách sửa ở hồ sơ |
|---|---|---|
| Chọn thành công chỉ để downstream tiếp tục | GREEN_LOG có 9 candidate nhưng pending 5 | Ghi cả technicalLabel, scope và reporting; không gọi toàn kỳ đủ |
| Gọi mọi dòng trong stack là lỗi gốc | Sửa amount 30000 hợp lệ của L06 | Tách CAUSE/BLOCKED và giữ root L07 |
| Xem FILTERED là dữ liệu cần sửa | Kéo L14 company 3000 vào scope | Giữ lý do lọc và phạm vi, không nới filter ngầm |
| Chuyển chuỗi lỗi sang 0 | L07 trông hợp kiểu nhưng số tiền bị bịa | Giữ raw, sử dụng artifact hợp lệ hoặc HOLD |
| Dùng customer mặc định cho mọi lỗi target | L09 bị gán C01 không có căn cứ | Sửa đúng C02 theo artifact, kiểm target lại |
| Đọc source line như khóa chứng từ | Không phân biệt L01/L16 namespace | So K bảy chiều, giữ primitive string và item 001 |
| Cộng snapshot sửa vào snapshot cũ | Đếm lại chín dòng đã hợp lệ | Tách phép tính lại candidate khỏi cập nhật target |
| Xóa stack để có 0 pending | Disposition còn 4 CAUSE+1 BLOCKED nhưng list trống | Tính readiness từ toàn disposition, đối chiếu expected |
| Chỉ xem SUM theo nhóm | L01+100/L02−100 vẫn qua | So từng K/payload và multiplicity trước SUM |
| Coi DTIS là audit vĩnh viễn | Mất evidence khi vòng đời lưu tạm thay đổi | Có chính sách lưu evidence tối thiểu được phép; không sửa retention thật trong bài |

Một lối sai khác là coi khi hết lỗi nhìn thấy thì mọi trường hợp đã được kiểm. Có thể packet chưa đầy đủ hoặc không có temporary storage phù hợp để truy dòng. Khi đó trạng thái đúng là thiếu evidence, không phải không có lỗi.

## Bài thực hành

Không cần tenant SAP cho các bài sau. Đầu vào là các bảng và code của ERROR-LAB-007-v1. Viết kết quả trước khi đọc phần đáp án; mọi “sửa” dưới đây chỉ là biến thể object tổng hợp trong bộ nhớ.

### Bài 1. Giải thích 18, 16, 14, 9, 5 và 4

**Đầu vào:** 16 source line, RC01–RC18 và bảng disposition trước correction. Một đồng nghiệp nói: “Có 18 dòng nhưng chỉ 9 dòng đúng, vậy 9 dòng lỗi”.

Hãy viết ba phương trình ở mức receipt, source line và selected line. Nêu bốn CAUSE theo bước, lý do; chỉ ra dòng BLOCKED và root. Giải thích vì sao hai REPLAY không giải quyết lỗi L07.

**Đầu ra:** Ba phương trình, một bảng năm dòng cần xử lý và một đoạn phản bác kết luận “9 dòng lỗi”.

### Bài 2. Đọc một rejected record tới tận raw

**Đầu vào:** logicalStack có L06, L07, L08, L09, L13; raw ở mục 6.1; không có evidence SAP thật. Chọn L09 và L06.

Với mỗi dòng, viết chuỗi request → run → receipt/source line/revision → K → bước/lý do → root → artifact cần. Cho biết trường nào thực sự sai theo hợp đồng và trường nào không được tự sửa.

**Đầu ra:** Hai phiếu lỗi, mỗi phiếu tối đa 10 dòng. Không bịa TSN, tên bảng vật lý, SID hoặc message SAP.

### Bài 3. So sánh ba ý định xử lý lỗi

**Đầu vào:** evaluate ban đầu và ba policy lab STOP, RED_LOG, GREEN_LOG. Tính technicalLabel, eligibleCandidateCount, pending, scope và reporting từng policy.

Vì sao GREEN_LOG không được gọi là đủ 14 selected line? Vì sao RED_LOG không tự chứng minh không có candidate hợp lệ? Nêu một yêu cầu nghiệp vụ có thể dẫn tới việc thảo luận chính sách khác, nhưng không tự thay cấu hình.

**Đầu ra:** Bảng ba dòng với năm field và một đoạn giải thích tách kỹ thuật khỏi dữ liệu/quyền.

### Bài 4. Tự tính tiền và nhóm sau correction

**Đầu vào:** Chín target ban đầu, bốn artifact ở mục 7.1, khóa không đổi, L06 được giải phóng khi L07 hợp lệ.

Tính số K và count/sum theo VND/USD sau cả bốn correction. Tính lại sáu bucket theo source/company/department/currency. Sau đó làm ca độc lập chỉ áp ba artifact đầu, không có FIX13.

**Đầu ra:** Bảng trước/ba sửa/bốn sửa, các bucket cuối, quyết định phạm vi của hai nhánh. Không cộng VND với USD hoặc cộng kết quả hai nhánh.

### Bài 5. Tổng đúng nhưng bàn giao sai

**Đầu vào:** expected1. Xét riêng năm candidate:

1. L01 tăng 100, L02 giảm 100.
2. Bỏ L04.
3. Đổi item của L04 từ 002 thành 999.
4. Thêm bản sao L04.
5. Đổi department L12 từ RETAIL thành SALES.

Với mỗi candidate, nêu tiền/count còn đúng hay không, loại diff sẽ bắt và vì sao kiểm SUM không đủ. Riêng ca 1, giải thích vì sao cả tổng sáu bucket vẫn khớp.

**Đầu ra:** Bảng năm dòng với missing/extra/changed/duplicate hoặc mô tả tương ứng; mọi ca đều phải có kết luận nghiệm thu.

### Bài 6. Kiểm hợp đồng correction trước khi áp

**Đầu vào:** state0, plan và permission trong oracle. Xét riêng:

- FIX07 đổi field thành period/value 202611.
- FIX07 mang baseSignature của L08.
- Thêm một proposal sửa L06.
- FIX13 có artifact UNKNOWN sau ba proposal hợp lệ.
- Giao lại nguyên bốn proposal sau khi đã áp thành công.

Nêu mã lỗi lab hoặc applied/replayed; cho biết original state0 hoặc fixed.state có được đổi hay không. Vì sao token LAB-ALLOW-007 không phải quyền sửa SAP?

**Đầu ra:** Bảng năm ca, quyết định và evidence bất biến cần giữ.

### Bài 7. Phân biệt lỗi dữ liệu với thiếu evidence

**Đầu vào:** Ba ghi chú độc lập.

A. “Request green, error stack trống”, không có manifest hoặc disposition.

B. Có đủ ERROR-LAB-007-v1 ban đầu, nhưng một người xóa logicalStack ở object xuất ra.

C. Có đủ kết quả sau correction nhưng người xem báo cáo chỉ được công ty 1000, không có evidence runtime SAP.

Với mỗi ghi chú, viết điều được biết, điều chưa được chứng minh và artifact cần thiết để kết luận phạm vi. Không đề xuất thử chạy lại thật, xóa request hoặc nới quyền.

**Đầu ra:** Ba kết luận tối đa sáu câu/mục; phải phân biệt thiếu evidence với đã thấy pending.

### Bài 8. Viết biên bản bàn giao có điều kiện

**Đầu vào:** Toàn bộ fixture và kết quả logic của nhánh đủ bốn artifact. Viết biên bản tối đa 12 dòng cho nhóm sẽ rà thiết kế tiếp.

Biên bản phải có scope/cut/identity, receipt/source/disposition trước sửa, bốn artifact và giới hạn field, khác biệt L06, full-row/bucket sau sửa, replay plan, phần SAP/quyền/runtime chưa kiểm. Không ghi đã load, đã repair, đã activation hoặc đã phát hành thật.

**Đầu ra:** Biên bản có thể đối chiếu lại từ bảng và một dòng riêng về nhánh nếu chưa có FIX13.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án gợi ý cho tám bài thực hành</summary>

### Bài 1

Receipt: 18=9 ACCEPT+4 CAUSE+1 BLOCKED+2 FILTERED+2 REPLAY. Source line: 16=9+4+1+2. Selected: 14=9+4+1. L07 AMOUNT, L08 LOOKUP, L13 CURRENCY ở LOGIC_TRANSFORM; L09 TARGET_CUSTOMER ở LOGIC_TARGET_CHECK. L06 BLOCKED theo G, root L07.

Không có chín dòng lỗi gốc. Có bốn CAUSE, một dòng hợp lệ bị giữ và hai dòng ngoài scope; hai receipt nhận lại là thông tin vận tải, không tạo thêm source line. L07 nhận lại vẫn payload "oops", không được đổi thành số hợp lệ vì receipt mới.

### Bài 2

| Trường | Phiếu L09 | Phiếu L06 |
|---|---|---|
| Identity | SYN-REQ-007/SYN-RUN-1/CUT-01 | Cùng request/run/cut |
| Nguồn | RC09/L09/rev1 | RC06/L06/rev1 |
| K | LAB_A/100/1000/2026/0L/7006/001 | LAB_A/100/1000/2026/0L/7004/001 |
| Bước/lý do | LOGIC_TARGET_CHECK/TARGET_CUSTOMER | GROUP/GROUP_BLOCKED |
| Giá trị | customer C404 ngoài domain lab | amount 30000, CC30 hợp lệ |
| Root | L09 | L07, cùng doc 7004/item 002 |
| Artifact | LAB-C09/FIX09 chỉ sửa customer→C02 | Không artifact sửa raw; đợi L07 hợp lệ |
| Không được đổi | K, period, currency, amount | Mọi field của L06; không gán AMOUNT error |

Các phiếu này là đường nối được kê trong fixture, không phải evidence đã đọc monitor SAP. L09 có payload candidate −1500 USD-cent nhưng chưa là ACCEPT; L06 không cần “chữa số tiền”.

### Bài 3

| Policy lab | technicalLabel | eligibleCandidateCount | pending | scope | reporting |
|---|---|---:|---:|---|---|
| STOP | CANCELLED | 0 | 5 | HOLD_UNRESOLVED | NOT_VERIFIED |
| RED_LOG | FAILED | 9 | 5 | HOLD_UNRESOLVED | NOT_VERIFIED |
| GREEN_LOG | SUCCESS | 9 | 5 | HOLD_UNRESOLVED | NOT_VERIFIED |

Eligible candidate là kết quả logic, không phải thực tế đã ghi hoặc hiển thị SAP. Màu SUCCESS do policy tổng hợp không tạo thêm năm K còn thiếu. FAILED cũng không xóa kết quả phân tích chín dòng đã đạt. Báo cáo tạm cho đội bộ phận có thể cần tập hợp lệ với nhãn thông tin thiếu; đó là yêu cầu thiết kế/quyền riêng, không là lý do tự đổi policy.

### Bài 4

| Nhánh | Current K | VND count/sum | USD count/sum, cent | Pending | Scope |
|---|---:|---|---|---:|---|
| Chưa sửa | 9 | 8/217000 | 1/10000 | 5 | HOLD |
| Chỉ FIX07/08/09 | 13 | 11/302000 | 2/8500 | 1, L13 | HOLD |
| Đủ bốn sửa | 14 | 12/312000 | 2/8500 | 0 | PASS_LOGIC_SCOPE |

OPS/VND/LAB_A/1000 sau đủ sửa=−5000+30000+15000+40000+10000=90000, count 5. Các lát cắt khác là SALES 140000/count 3, RETAIL 50000/count 2, EXPORT 8500 USD-cent/count 2 của LAB_A/1000; LAB_A/2000/RETAIL 25000/count 1 và LAB_B/1000/SALES 7000/count 1. Thêm số âm L09 làm USD giảm 1500 cent, không phải tăng.

L06 giải phóng đóng 30000 VND dù không có correction riêng. VND thiếu FIX13 kém 10000, count kém 1; không chỉ đếm bốn ticket mà quên item bị giữ theo nhóm. Hai nhánh là ca độc lập, không cộng 13 với 14.

### Bài 5

| Candidate sai | Kiểm count/tiền | Diff so expected1 | Kết luận |
|---|---|---|---|
| L01+100, L02−100 | Count 14, VND 312000, USD 8500; mọi bucket vẫn khớp | changed 2 | FAIL payload |
| Bỏ L04 zero | Count 13; tiền khớp | missing 1 | FAIL đủ dòng |
| Đổi item L04→999 | Count 14; tiền khớp | missing 1, extra 1 | FAIL danh tính |
| Trùng L04 | Count 15; tiền khớp | duplicate 1 | FAIL multiplicity |
| L12→SALES | Count 14; tiền khớp | changed 1; nhóm RETAIL/SALES sai | FAIL payload/nhóm |

Ở ca 1, L01 và L02 cùng source/company/department/currency nên +100 và −100 bù trừ trong cùng bucket. Kiểm toàn dòng vẫn cần ngay cả khi đã có tổng nhóm. Count chỉ là điều kiện cần, chưa phải bằng chứng đủ để kết luận đúng K.

### Bài 6

| Ca | Kết quả lab | Bất biến cần kiểm |
|---|---|---|
| Đổi period | PROVENANCE | state0 không đổi |
| Signature L08 gắn FIX07 | RAW_BINDING | state0 không đổi |
| Sửa L06 | PLAN | state0 không đổi |
| Artifact cuối sai | PROVENANCE | state0 không đổi dù bản sao bên trong đã xử lý trước khi ném lỗi |
| Replay bốn proposal đúng | applied 0/replayed 4 | fixed.state/audit không đổi |

Đây là tính chất copy-on-write của hàm phục vụ học tập. Không suy rằng một transaction SAP hoặc cả luồng downstream cũng rollback như vậy. Token chỉ là một literal được cấp cho bài tập; quyền thật cần đúng người, phạm vi, hoạt động và quy trình phê duyệt.

### Bài 7

A: Chỉ biết ghi chú báo màu green và list trống, chưa có evidence đủ nguồn hay đúng dòng. Giữ HOLD_EVIDENCE; hồ sơ cần identity/option/release, các bước/manifest, disposition và đối chiếu target cùng scope/cut được phép. Không gọi 0 lỗi nhìn thấy là 0 lỗi toàn phạm vi.

B: Đã biết còn 4 CAUSE+1 BLOCKED từ disposition độc lập. Xóa logicalStack không sửa dữ liệu; readiness vẫn HOLD_UNRESOLVED/pending 5. Giữ bằng chứng nguồn gốc và danh sách root, không coi việc list trống là resolution.

C: Logic fixture đã đạt 14 K, nhưng người xem company 1000 không cùng scope với bảng toàn 1000/2000. Cần phiếu phạm vi người xem và đối chiếu riêng trên tập được phép cùng cut; không mở quyền để làm bằng nhau. SAP runtime/reporting vẫn NOT_VERIFIED, chưa phát hành thật.

### Bài 8

```text
ERROR-LAB-007-v1, SYN-REQ-007/SYN-RUN-1, CUT-01; toàn bộ là tổng hợp.
Scope: LAB_A/LAB_B, client 100, company 1000/2000, period 202612.
18 receipts/16 source lines/2 REPLAY/2 FILTERED.
Trước sửa 9 ACCEPT/4 CAUSE/1 BLOCKED; HOLD 5 selected K.
L07/L08/L13 lỗi biến đổi, L09 lỗi target logic; L06 root L07.
FIX07/FIX08/FIX09/FIX13 gắn LAB-C07/08/09/13 và raw rev1.
Chỉ đổi amountMinor/costCenter/customer/currency đúng dòng, rev2.
L06 giải phóng theo nhóm, raw không đổi, vẫn rev1.
Sau đó 14 K, VND 312000/USD 8500 cent, sáu bucket đúng.
Full-row missing/extra/changed/duplicate 0; L04 zero còn.
Replay plan applied 0/replayed 4, state/audit bất biến trong oracle.
PASS logic; SAP/quyền/runtime/load/activation/reporting chưa kiểm.
```

Nếu chưa có FIX13: 13 K, VND 302000/USD 8500 cent, còn L13 và HOLD toàn scope; không đổi số chuẩn để kết luận đủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một record đã tạo được target candidate vẫn có thể là CAUSE thay vì ACCEPT?
2. Một record ở logicalStack có nhất thiết có field riêng bị sai không? Root giúp tránh quyết định sửa sai như thế nào?
3. Full update mode của error DTP có chứng minh đã đọc đủ nguồn nghiệp vụ tại CUT-01 không?
4. Vì sao cần cả disposition lẫn tập current khi đánh giá một stack trống?
5. Những bằng chứng nào phân biệt L06 được giải phóng theo nhóm với L07 được correction?
6. Một run ID mới hoặc replay plan tăng số lần xử lý có buộc tăng current hoặc số audit correction không?
7. Sau PASS_LOGIC_SCOPE, còn những điều kiện nào chưa cho phép tuyên bố báo cáo SAP thật đã sẵn sàng?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Candidate chỉ chứng minh đã qua phép biến đổi đang xét. L09 có amount−1500/USD nhưng customer C404 bị LOGIC_TARGET_CHECK chặn; phải giữ stage/reason và không tính nó vào ACCEPT ban đầu.
2. Không. L06 có dữ liệu riêng hợp lệ nhưng nhóm G có root L07; nếu coi cả stack là nguyên nhân sẽ sửa nhầm amount30000. Root nối ảnh hưởng về đúng nguồn lỗi và bảo vệ dòng lành khỏi correction không có artifact.
3. Không. Full nói về cách đọc tập DTIS của luồng lỗi theo tài liệu tương ứng; nó không là manifest đầy đủ của nguồn/công ty/kỳ. Tính đầy đủ CUT-01 cần evidence phạm vi và tập ID riêng, chưa có thì HOLD.
4. List trống có thể do đã giải quyết, do mất evidence hoặc do bị xóa khỏi object. Disposition cho biết pending có còn không; current và expected độc lập cho biết K/payload có đủ và đúng không. Không lấy một danh sách thay cho cả hai phép kiểm.
5. L06 vẫn raw/rev1 và chỉ đổi disposition khi root L07 hết lỗi; không có artifact sửa L06. L07 có FIX07/LAB-C07, amount oops→15000, raw binding, rev1→rev2 và một audit tương ứng. Hai đường giải thích không thay thế nhau.
6. Không. Run là danh tính thực thi, không là nghiệp vụ; replay plan đúng sau sửa cho applied0/replayed4, current và audit không đổi trong oracle. Những lần nhận lại nguồn cũng không tự chữa payload oops cũ; cần phân loại danh tính và nội dung, không chỉ đếm lần chạy.
7. Vẫn chưa xác minh đúng release/runtime và lựa chọn DTP thật, tính đầy đủ provider, trạng thái lưu/activation/đích, phạm vi người xem, quyền sửa và phê duyệt reporting. PASS object lab không cấp các quyền ấy hoặc chứng minh phục hồi/hiệu năng SAP.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi scope/CUT-01, source/client/company/period, request/run và manifest; chỗ thiếu evidence được giữ HOLD, không bịa TSN hoặc quan hệ dòng.
- [ ] Policy kỹ thuật, cổng dữ liệu và cổng quyền/reporting tách riêng; RED_LOG/GREEN_LOG/STOP được ghi là nhãn lab, không tự áp runtime SAP.
- [ ] Đối soát đúng18 receipt/16 source line/14 selected; hai REPLAY và hai FILTERED không bị đếm thành lỗi nguồn cần sửa.
- [ ] Bốn CAUSE đúng stage/reason; L06 BLOCKED chỉ root L07, không bị gán AMOUNT hoặc thêm correction riêng.
- [ ] K bảy chiều giữ namespace và primitive string, phân biệt L01/L02 theo item và L01/L16 theo source.
- [ ] Candidate ban đầu đủ9 K với L04 zero, VND8 dòng/217000 và USD1 dòng/10000-cent; sáu bucket khớp expected0.
- [ ] Bốn proposal giữ request/cut/artifact/raw binding, field duy nhất và rev1→rev2; K/period/raw gốc không bị sửa ngầm.
- [ ] Sau đủ sửa có14 K/VND12 dòng312000/USD2 dòng8500-cent; L06 rev1, L07/08/09/13 rev2 và từng payload khớp expected1.
- [ ] Nhánh ba sửa giữ13 K/VND302000/USD8500-cent và HOLD pending L13; không cộng với hoặc thay chuẩn nhánh đủ bốn sửa.
- [ ] Replay correction applied0/replayed4 giữ nguyên state/audit; lỗi proposal cuối không đổi state0 và không được gọi là bảo đảm transaction SAP.
- [ ] Full-row/multiplicity bắt bù trừ, mất zero, đổi K, duplicate và department sai; xóa logicalStack không làm pending biến mất.
- [ ] Kết luận giới hạn PASS logic fixture; quyền/retention/DTIS/reporting/runtime SAP chưa kiểm, không có load/repair/rollback/activation hoặc phát hành thật.

## 10. Chuyển kết quả học tập thành câu hỏi kiểm chứng được phép

Khi một nhóm sau này có công việc SAP được cho phép riêng, hồ sơ này giúp họ xác định cần bằng chứng gì: đúng DTP/Transformation/release, option xử lý lỗi, phạm vi dữ liệu, bước phát sinh lỗi, quan hệ source line–K, phần hợp lệ, phần bị giữ và phép đối chiếu sau xử lý. Nó không thay kế hoạch thực thi được phê duyệt hoặc cấp quyền cho bất kỳ thao tác nào.

Một kết luận tốt nêu được cả phần đã chứng minh lẫn phần chưa biết. Trong ERROR-LAB-007-v1, chín candidate ban đầu đúng nhưng toàn phạm vi thiếu năm K. Sau bốn correction có artifact, 14 K khớp expected và tiền cuối là 312000 VND/8500 USD-cent riêng biệt. Tính đúng này đến từ disposition, toàn K/payload và nhóm, không đến từ một màu request.

Điểm cần mang sang bài tiếp theo là: **đọc lỗi tới đúng danh tính và đúng biên; sửa có căn cứ; đối chiếu lại toàn phần bị ảnh hưởng; không biến việc hết dòng trong một danh sách lỗi thành bằng chứng báo cáo đã đầy đủ**.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ cơ chế và giới hạn sản phẩm. ERROR-LAB-007-v1, các số tiền, mã Lxx/RCxx, policy và artifact là thiết kế riêng của bài. Một số trang Help trả giao diện động không đọc được toàn thân; nội dung tương ứng được xác minh qua chỉ mục chính thức. Bản PDF mở được mang nhãn 2023 SPS00/ngày 23-02-2024; đường latest không đóng băng phiên bản. Không coi các nguồn này là xác nhận landscape thật.

1. [SAP BW/4HANA 2.0 Modeling User Guide — Options for Error Handling, trang 525–526, bản 26-10-2021](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/2021.00/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=525): bản PDF được mở kiểm về lựa chọn dừng/truy dòng/lưu lỗi/cập nhật hợp lệ và trạng thái; chỉ áp dụng lập luận theo release đã ghi.
2. [SAP Help — Handling Data Records with Errors](https://help.sap.com/docs/PRODUCT_ID/c785be6ce177492a825d45527a2a389d/42fbd598481e1a61e10000000a422035.html): các vị trí kiểm lỗi, DTIS và error DTP; không phải bản đặc tả policy của lab.
3. [SAP Help — Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/42fa1acfcf2c1aa2e10000000a422035.html): vai trò lưu trung gian/error stack và vòng đời theo request/cấu hình.
4. [SAP Help — Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html): request/run, các bước/package, message và phạm vi ý nghĩa của Repair.
5. [SAP Learning — Optimizing Data Loading](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/optimizing-data-loading_aa63ce39-4338-4a10-94a9-e1244efd9731): runtime Transformation, Extraction Grouped By và DTIS; cần kiểm đúng release trước áp dụng.
6. [SAP BW/4HANA 2023 SPS00 Modeling User Guide, trang 192–193](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=192): tài liệu nền được mở kiểm nhãn phiên bản và mục xử lý record lỗi; không tuyên bố đã đọc SAP Note được dẫn nhưng không được cấp.
7. [SAP Learning — Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): phân biệt activation của Standard với compression của Data Mart và quan hệ request; chỉ dùng giới hạn lập luận phục hồi, không thao tác.



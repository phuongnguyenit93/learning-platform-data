# Lab: Lặp lại kịch bản lỗi dữ liệu hoặc giao dịch dở dang và lưu bằng chứng đối chiếu

## 1. Mục tiêu và kết quả đầu ra của bài thực hành

Khi lựa chọn và triển khai ERP, một bản demo “tạo đơn thành công” chưa chứng minh giải pháp xử lý tốt **dữ liệu sai, luồng tích hợp bị gián đoạn hoặc chứng từ mới hoàn thành một phần**. Những tình huống đó lại quyết định chất lượng tồn kho, công nợ, bút toán và khả năng phục hồi sau go-live.

Trong phạm vi **ERP_IMPLEMENTATION**, việc lập kế hoạch và triển khai ERP kéo dài từ lựa chọn giải pháp, khảo sát fit–gap đến tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Bài lab này tập trung vào một kỹ năng nối các giai đoạn đó: **chạy lại cùng một tình huống có lỗi hoặc giao dịch dở dang trong môi trường kiểm thử, rồi lưu bằng chứng đủ để người khác tái hiện và đối chiếu**.

Sau bài học, người học có thể:

1. Định nghĩa kịch bản âm tính (negative test) và kịch bản giao dịch từng phần (partial transaction) bằng dữ liệu, điều kiện đầu vào và kết quả kỳ vọng cụ thể.
2. Tạo đường cơ sở trước thử nghiệm; chạy lần đầu, sửa hoặc phục hồi, rồi chạy lại mà không làm lẫn số liệu giữa các lần.
3. Ghi chính xác **chứng từ nguồn và đích**, **cấu hình có hiệu lực**, **nhật ký xử lý**, **trạng thái giao dịch**, **kết quả đối soát** và **quyết định đạt/chưa đạt**.
4. So sánh hai giải pháp hoặc hai cấu hình ERP trên cùng điều kiện kiểm tra, có xét những khác biệt hợp lệ về thời điểm ghi sổ và xử lý ngoại lệ.
5. Đưa phát hiện vào fit–gap, thiết kế tích hợp, migration, SIT/UAT, runbook và bộ hồ sơ nghiệm thu.

**Sản phẩm học tập** của một lần chạy là một *evidence pack* gồm mã ca và mã lần chạy, dữ liệu đầu vào, phiên bản môi trường/cấu hình, chứng từ, kết quả trước–sau, đối soát, lỗi, hành động sửa, kết quả chạy lại và xác nhận của người phụ trách.

> Tất cả tên doanh nghiệp, giá trị tiền, mã chứng từ và cấu hình dưới đây đều là **giả định để học tập**. Chỉ thực hiện thao tác gây lỗi trên môi trường thử nghiệm cô lập bằng dữ liệu giả hoặc dữ liệu đã được cho phép và khử thông tin nhạy cảm. Không cố ý sửa chứng từ đã ghi sổ trên production.

## 2. Những gì phải được chứng minh khi chạy lại một ca lỗi

Một ca thử hoàn chỉnh không chỉ có hai trạng thái “lỗi” và “hết lỗi”. Cần quan sát sự biến đổi dữ liệu từ đầu đến cuối:

| Tầng kiểm chứng | Câu hỏi cần trả lời | Dấu vết cần có |
|---|---|---|
| **Dữ liệu nguồn** | Giao dịch, mã hàng, đơn vị tính, khách hàng hoặc nhà cung cấp ban đầu là gì? | Dòng đầu vào, ID ngoài ERP, thời điểm và tổng kiểm soát. |
| **Cấu hình** | ERP đang dùng bảng mapping, quyền, workflow, quy tắc định khoản và phiên bản tích hợp nào? | Bản xuất cấu hình hoặc ảnh màn hình có phiên bản, người xác nhận. |
| **Tiếp nhận** | Hệ thống nhận thành công, từ chối, đưa vào hàng đợi hay xử lý một phần? | Response, log, mã lỗi, correlation/event ID. |
| **Chứng từ nghiệp vụ** | Đã tạo chứng từ nào, trạng thái gì, liên kết với dòng nguồn nào? | Số PO/SO, phiếu nhận/xuất, hóa đơn, dòng và trạng thái. |
| **Hạch toán** | Đã phát sinh bút toán chưa; nếu có thì số dư kho, AP/AR và GL đúng không? | Journal ID, kỳ, tài khoản, Nợ/Có và đối soát sổ phụ–GL. |
| **Phục hồi/chạy lại** | Lần chạy lại tạo đúng phần thiếu hay phát sinh trùng? | Log retry, ID trước–sau, số giao dịch và tổng tiền. |
| **Kết luận** | Ca thử đã đạt tiêu chí nào, còn sai lệch gì và ai chấp nhận? | Biên bản PASS/FAIL/BLOCKED, defect, người duyệt. |

Cần phân biệt:

- **Lỗi dữ liệu:** đầu vào không đáp ứng ràng buộc, chẳng hạn mã hàng chưa tồn tại, đơn vị tính không có ánh xạ hoặc tài khoản bị ngừng dùng.
- **Giao dịch dở dang:** quy trình mới hoàn thành một phần **hợp lệ** (đã nhận 60/100 hàng, đã giao 20/30) hoặc bị ngắt giữa các bước (đã ghi chứng từ nguồn nhưng chưa ghi được đích). Hai loại tình huống này có cách xử lý khác nhau.
- **Lỗi tích hợp tạm thời:** mạng timeout, hàng đợi trì hoãn, phản hồi thất lạc; hệ thống có thể đã ghi giao dịch dù bên gửi nghĩ chưa thành công.
- **Lỗi đối soát:** tổng số liệu hoặc quan hệ chứng từ không khớp; có thể do sai dữ liệu, sai mapping, khác thời điểm chốt hoặc sai bút toán.

**Nguyên tắc quan trọng:** “Chạy lại” không có nghĩa là nhập thêm giao dịch vào trạng thái đang bẩn. Mỗi lần phải biết rõ trạng thái ban đầu, các thao tác đã thực hiện và tác động còn tồn tại.

## 3. Thiết lập phòng lab có thể lặp lại

### 3.1. Phạm vi và điều kiện an toàn

Nên dùng môi trường **sandbox, development hoặc QA/SIT** được cấp quyền, tách khỏi dữ liệu và tài khoản production. Phải có phương án reset về snapshot/seed đã xác nhận hoặc một bộ định danh mới hoàn toàn tách biệt. Nếu dùng hệ thống cloud không hỗ trợ snapshot trực tiếp, áp dụng cách tạo bộ dữ liệu thử mới có tiền tố run riêng và kiểm tra trạng thái trống trước khi chạy.

Để so sánh hai giải pháp A và B, các điều kiện cần cố định:

| Nhóm điều kiện | Cách thiết lập để kết quả so sánh công bằng |
|---|---|
| Pháp nhân, kho, tiền tệ, kỳ kế toán | Dùng cùng phạm vi nghiệp vụ; ghi khác biệt cấu hình hợp lệ. |
| Dữ liệu chủ | Mã hàng, đối tác, đơn vị tính và số dư đầu kỳ tương đương sau mapping. |
| Dữ liệu giao dịch | Cùng số lượng, giá, thuế giả định, ID nguồn và thứ tự sự kiện. |
| Phiên bản | Lưu phiên bản ERP, connector, mapping, workflow và posting rule của mỗi bên. |
| Quyền thao tác | Vai trò có quyền tương đương; kiểm tra riêng ca quyền bị từ chối. |
| Tốc độ đồng bộ | Dùng thời hạn chờ theo SLA/tần suất thiết kế; không mặc định batch bằng real-time. |
| Cách đo | Cùng công thức, trạng thái cuối cần đạt, ngày chốt và cách xử lý ngoại lệ. |
| Năng lực xử lý lỗi | Cùng cơ hội sửa dữ liệu và chạy lại; ghi lượng thao tác bổ sung của từng giải pháp. |

Không yêu cầu hai ERP phải có cùng tên màn hình hoặc cùng tên tài khoản trung gian; yêu cầu **cùng kết quả nghiệp vụ và khả năng truy vết**. Nếu một bên cho phép kiểm tra trước khi ghi sổ còn bên kia dùng phê duyệt sau tiếp nhận, phải mô tả cơ chế và đánh giá rủi ro theo tiêu chí chung.

### 3.2. Bộ dữ liệu mẫu

Tạo dữ liệu **giả định, ổn định** và ghi phiên bản bộ seed, ví dụ **SEED-ERP-LAB-v1**.

| Đối tượng | Giá trị giả định | Dùng trong kịch bản |
|---|---|---|
| Pháp nhân | CO-LAB-01, tiền tệ VND, kỳ P-LAB | Mọi ca |
| Nhà cung cấp | SUP-LAB-01, trạng thái hoạt động | Giao dịch mua |
| Khách hàng | CUS-LAB-01, trạng thái hoạt động | Giao dịch bán/hóa đơn |
| Vật tư | ITEM-A, đơn vị chuẩn **chiếc** | Nhận hàng từng phần |
| Mã từ hệ thống ngoài | EXT-A, đơn vị **hộp**; khi mapping hợp lệ: **1 hộp = 10 chiếc** | Lỗi dữ liệu |
| Kho | WH-LAB-01 | Đơn bán, mua và tồn kho |
| Thuế mô phỏng | 10%, chỉ dùng để tính ví dụ có ghi rõ điều kiện | Hóa đơn mua/bán |
| Số dư đầu kỳ cho ca mua | Không có tồn ITEM-A, không có AP và GR/IR liên quan | Kiểm tra tăng tồn và công nợ |

Đối với những ca sử dụng cùng tên vật tư nhưng khác mục đích, phải **reset về seed** hoặc dùng mã bộ dữ liệu tách riêng như CASE-DATA/CASE-PO/CASE-RETRY. Không được cộng dồn số tồn và công nợ của các ca độc lập rồi kết luận đối soát sai.

### 3.3. Chuẩn bị phân quyền và tài liệu

Phân công tối thiểu:

- **Chủ nghiệp vụ mua hàng/kho/bán hàng:** xác nhận giao dịch, dữ liệu chủ và kết quả xử lý ngoại lệ.
- **Kế toán:** xác nhận sự kiện ghi nhận, tài khoản, kỳ, thuế giả định và sổ phụ–GL.
- **CNTT/tích hợp:** thiết lập connector, thu log, lưu mapping, tạo lỗi mô phỏng và kiểm tra retry.
- **Tester/QA:** khóa bộ dữ liệu, trình tự thao tác, mã ca, bằng chứng và kết quả.
- **Chủ quyết định:** duyệt tiêu chí PASS, mức rủi ro và ngoại lệ nghiệm thu.

Trước khi thử, có bản **quy tắc nghiệp vụ và định khoản được phê duyệt cho lab**, cùng bảng mapping dữ liệu, ma trận quyền, danh sách nguồn–đích và bộ ca thử. Không điều chỉnh quy tắc sau khi thấy lỗi mà không ghi phiên bản và lý do.

## 4. Quy trình chuẩn cho một lần chạy và lần chạy lại

~~~mermaid
flowchart TD
    A["Ghi case ID, run ID và tiêu chí kỳ vọng"] --> B["Xác minh seed, dữ liệu và cấu hình ban đầu"]
    B --> C["Chạy tình huống có lỗi hoặc giao dịch từng phần"]
    C --> D["Chụp trạng thái chứng từ, log và sổ phụ/GL"]
    D --> E{"Kết quả đạt tiêu chí của pha này?"}
    E -->|Có| F["Lưu bằng chứng PASS của pha"]
    E -->|Không| G["Ghi defect, xác định nguyên nhân và phạm vi"]
    G --> H["Khắc phục trong môi trường thử; ghi phiên bản thay đổi"]
    H --> I["Reset hoặc tiếp tục theo runbook có kiểm soát"]
    I --> J["Chạy lại, kiểm tra trùng và đối soát"]
    J --> K["Lưu chứng từ, cấu hình, log và bảng so sánh"]
    F --> K
    K --> L["Kết luận và người có thẩm quyền xác nhận"]
~~~

Mỗi lần chạy gồm các bước:

1. **Tạo run ID duy nhất**, ví dụ RUN-A-DATA-01-R1; xác định ca, nền tảng, người thực hiện, thời điểm và build.
2. **Xác nhận trạng thái đầu:** số dư kho/AP/AR/GL theo bộ seed, không có chứng từ từ run trước, hàng đợi tích hợp trống hoặc đã có số lượng được ghi lại.
3. **Lưu bản cấu hình có hiệu lực:** mapping, quy tắc phê duyệt, tài khoản, đơn vị tính, batch schedule và phiên bản tích hợp.
4. **Thực hiện đúng thứ tự sự kiện**; ghi đầu vào và phản hồi của từng bước, kể cả thao tác cố ý gây lỗi.
5. **Truy vết kết quả:** chứng từ nguồn/đích, trạng thái, dòng chi tiết, sổ phụ, bút toán, log và cảnh báo.
6. **Đối chiếu với kỳ vọng:** đếm giao dịch, kiểm tra số lượng, giá trị, phần còn mở, cân đối Nợ–Có, sai lệch hoặc trạng thái chờ.
7. **Nếu cần khắc phục**, ghi điều gì được sửa, ai duyệt, có reset về seed hay tiếp tục từ trạng thái đang dở dang và vì sao.
8. **Chạy lại và ghi kết quả độc lập**, không ghi đè bằng chứng lần lỗi; phân biệt “R1” và “R2”.
9. **Kết luận PASS/FAIL/BLOCKED** với lý do, điều kiện chưa đạt, defect ID và người xác nhận.

**PASS của lần chạy sau không xóa lịch sử FAIL của lần trước**. Cả hai tạo thành bằng chứng năng lực phát hiện lỗi, sửa và phục hồi của giải pháp.

## 5. Ma trận kịch bản đối chứng cần thực hiện

Để người học vừa thấy lỗi dữ liệu, vừa thấy giao dịch dở dang, sử dụng ít nhất bốn ca sau. Các ca **độc lập** và cần reset hoặc dùng namespace riêng.

| Case ID | Tác nhân/tình huống | Kết quả phải kiểm tra | Trọng tâm đối chứng |
|---|---|---|---|
| **DATA-01** | Đơn từ ngoài ERP có đơn vị “hộp” chưa ánh xạ sang “chiếc” | Đầu vào bị từ chối/đưa vào ngoại lệ an toàn; không tự ghi tồn sai; sau sửa mapping chỉ xử lý đúng một lần | Dữ liệu chủ, lỗi schema/mapping và chạy lại |
| **PART-02** | PO 100 chiếc, mới nhận 60, mới hóa đơn 50 | Đúng số còn nhận, số đã nhận chưa hóa đơn, AP, tồn và GR/IR; chứng từ mở được giữ | Chứng từ một-nhiều và định khoản một phần |
| **RETRY-03** | Hóa đơn bán được ERP ghi nhận nhưng bên gửi bị timeout và gửi lại cùng ID | Chỉ một hóa đơn và một tác động kế toán, phản hồi có thể truy vết | Idempotency, log, duplicate control |
| **CUT-04** | Tải hai khoản AR còn mở, dừng sau khoản thứ nhất rồi chạy tiếp | Đủ hai khoản, tổng không nhân đôi, đối soát và liên kết mã cũ–mới | Migration, khôi phục, đối soát số dư |

Mỗi ca cần tách rõ **pha tạo bất thường**, **pha quan sát** và **pha khắc phục/chạy lại**. Không dùng dữ liệu của ca PART-02 để tính tổng với CUT-04, vì mục tiêu và trạng thái gốc khác nhau.

## 6. Ca DATA-01: lỗi ánh xạ đơn vị tính

### 6.1. Dữ liệu và điều kiện đầu

Hệ thống ngoài ERP gửi một đơn **SO-EXT-D01** gồm **6 hộp EXT-A** vào ERP; theo danh mục chuẩn được duyệt, EXT-A tương ứng ITEM-A, **1 hộp = 10 chiếc**, tức **60 chiếc**. Để mô phỏng lỗi, ở **run R1** bảng mapping trong môi trường thử **chưa có đơn vị “hộp”** của nguồn; các trường mã khách, kho, giá và quyền vẫn hợp lệ.

Đầu vào mẫu dạng CSV:

~~~csv
external_order_id,line_id,customer_id,item_external,uom,quantity,warehouse
SO-EXT-D01,10,CUS-LAB-01,EXT-A,BOX,6,WH-LAB-01
~~~

Bảng mapping kỳ vọng sau khắc phục:

| Source item | Source UoM | Target item | Target UoM | Hệ số | Phiên bản |
|---|---|---|---|---:|---|
| EXT-A | BOX | ITEM-A | PCS | 10 PCS / BOX | MAP-v2 |

MAP-v1 chưa có dòng trên; sự khác biệt phải được lưu rõ trong evidence pack.

### 6.2. Trình tự R1 – chạy với dữ liệu chưa ánh xạ

1. Kiểm tra trạng thái ban đầu: không có SO-EXT-D01 hoặc chứng từ nhập khẩu tương ứng; tồn và journal thuộc ca không bị ảnh hưởng.
2. Gửi file hoặc sự kiện có **external order ID và line ID** như trên.
3. Ghi lại phản hồi, mã lỗi, trạng thái hàng đợi và thời điểm nhận.
4. Tìm theo external ID trong ERP và kiểm tra chứng từ/line đã được tạo ở trạng thái nào.
5. Kiểm tra tồn kho, lệnh giao hàng và bút toán để bảo đảm **không có tác động nghiệp vụ trái phép** từ dòng thiếu mapping.

**Kỳ vọng:** hệ thống phát hiện đơn vị không ánh xạ và **từ chối dòng hoặc giữ toàn giao dịch ở trạng thái ngoại lệ có thể theo dõi** theo chính sách đã định nghĩa. Nếu ERP cho phép tạo đơn nháp chưa có tác động kho/kế toán, cần mô tả rõ; không mặc định mọi giải pháp phải từ chối toàn bộ header. Không được tự coi 6 BOX là 6 PCS rồi phát sinh giao dịch sai.

### 6.3. Trình tự R2 – sửa và chạy lại

1. Chủ dữ liệu phê duyệt ánh xạ EXT-A/BOX → ITEM-A/PCS với hệ số 10; lưu MAP-v2 và dấu vết thay đổi.
2. Không tự tạo một đơn mới nếu hệ thống đã có bản nháp; xác định cơ chế sửa hàng đợi hoặc retry theo external ID.
3. Chạy lại cùng sự kiện qua tuyến xử lý được thiết kế; nếu dữ liệu không thể retry, tái nhập theo quy tắc được ghi rõ.
4. Kiểm tra **một** đơn hợp lệ với tổng lượng **60 PCS**, đúng kho và ID nguồn; không phát sinh đơn trùng.
5. Kiểm tra trạng thái lỗi R1 đã đóng có lý do, thời điểm, người thao tác và liên kết đến kết quả R2.

| Bằng chứng phải lưu | R1 với MAP-v1 | R2 với MAP-v2 |
|---|---|---|
| File/sự kiện đầu vào | 6 BOX, external ID SO-EXT-D01 | Chính nội dung nguồn hoặc bản retry có ID giữ nguyên |
| Mapping | Không có UoM hợp lệ | BOX → PCS, hệ số 10 |
| Log/hàng đợi | Lỗi mã đơn vị, trạng thái xử lý | Xử lý thành công, tham chiếu lỗi cũ |
| Chứng từ | Không có chứng từ post sai; nháp/ngoại lệ được giải thích | Một SO, 60 PCS |
| Tồn/GL | Không có tác động không được phép | Không tự tạo bút toán chỉ vì nhập SO, trừ chính sách đã duyệt quy định khác |

**Điểm học thuật:** lỗi mapping có thể chỉ lộ ra trong giao dịch thực tế dù danh mục hàng đã nhập thành công. Vì vậy, lab phải giữ chứng cứ **dữ liệu nguồn + mapping đang dùng + kết quả chứng từ**, không chỉ ảnh màn hình lỗi.

## 7. Ca PART-02: nhận và lập hóa đơn một phần

### 7.1. Tiền đề và giả định kế toán

Dùng một bộ dữ liệu riêng bắt đầu từ số dư 0 cho vật tư và các tài khoản liên quan. Công ty tạo **PO-LAB-100**, mua **100 chiếc ITEM-A**, giá **250.000 đồng/chiếc chưa thuế**, kho WH-LAB-01. Thuế mô phỏng **10%**, hàng được ghi nhận theo phương pháp kê khai thường xuyên, sử dụng tài khoản trung gian **GR/IR** (hàng nhận chưa hóa đơn). Đây là giả định cho bài tập, không áp đặt cấu hình ghi sổ của mọi doanh nghiệp.

Các bước:

1. **PO:** đặt 100 chiếc, tổng chưa thuế **25.000.000 đồng**. Chỉ tạo PO chưa làm tăng hàng tồn hay AP trong ví dụ.
2. **GR1:** nhận **60 chiếc**, trị giá **15.000.000 đồng**; còn **40 chiếc chưa nhận**.
3. **AP1:** nhà cung cấp lập hóa đơn cho **50 chiếc**, giá chưa thuế **12.500.000 đồng**, thuế mô phỏng **1.250.000 đồng**, phải trả **13.750.000 đồng**.
4. Dừng tại đây để kiểm tra **giao dịch dở dang hợp lệ**, chưa tự đóng PO hay GR/IR.

### 7.2. Chứng từ và quan hệ cần ghi

~~~text
PO-LAB-100 / dòng 10: đặt 100 ITEM-A, 250.000 đ/chiếc
    GR-LAB-101 / dòng 10: nhận 60, tham chiếu PO-LAB-100/10
        AP-LAB-201 / dòng 10: hóa đơn 50, đối chiếu GR-LAB-101/10

Trạng thái tại điểm dừng:
    Đã đặt: 100
    Đã nhận: 60
    Đã lập hóa đơn: 50
    Chưa nhận: 40
    Đã nhận nhưng chưa hóa đơn: 10
~~~

Không được cộng 40 chiếc chưa nhận với 10 chiếc đã nhận chưa hóa đơn rồi gọi chung là “50 chiếc còn nhận”. Đây là hai nghĩa vụ và hai trạng thái riêng.

### 7.3. Bút toán kỳ vọng tại điểm dừng

**GR1:**

| Nợ | Có | Giá trị |
|---|---|---:|
| Hàng tồn kho | GR/IR | 15.000.000 đồng |

**AP1:**

| Nợ | Có | Giá trị |
|---|---|---:|
| GR/IR | Công nợ phải trả | 12.500.000 đồng |
| Thuế đầu vào giả định đủ điều kiện ghi riêng | Công nợ phải trả | 1.250.000 đồng |

**Kỳ vọng đối soát:**

| Chỉ tiêu | Công thức | Kết quả |
|---|---|---:|
| Lượng còn được nhận | 100 − 60 | **40 chiếc** |
| Đã nhận chưa được hóa đơn | 60 − 50 | **10 chiếc** |
| Giá trị tồn đã nhận | 60 × 250.000 | **15.000.000 đồng** |
| Giá trị GR/IR còn mở | 15.000.000 − 12.500.000 | **2.500.000 đồng Có** |
| AP còn phải trả | 12.500.000 + 1.250.000 | **13.750.000 đồng Có** |
| Tổng Nợ/Có của AP1 | 12.500.000 + 1.250.000 = 13.750.000 | **Cân** |

Giá trị GR/IR còn mở **2.500.000 đồng** đại diện cho 10 chiếc đã nhận chưa có hóa đơn theo giá giả định. Hệ thống không được mặc định PO hoàn tất hoặc tự tạo hóa đơn cho toàn bộ 60/100 chiếc.

### 7.4. Chạy tiếp từ trạng thái dở dang

Nếu runbook yêu cầu **tiếp tục** giao dịch thay vì reset, ghi rõ snapshot tại điểm dừng rồi:

1. Nhận tiếp **40 chiếc** bằng GR2, trị giá **10.000.000 đồng**.
2. Lập hóa đơn AP2 cho **50 chiếc còn lại** (gồm 10 chiếc nhận ở GR1 và 40 chiếc nhận ở GR2), giá chưa thuế **12.500.000 đồng**, thuế giả định **1.250.000 đồng**, AP phát sinh thêm **13.750.000 đồng**.
3. Đối soát lại quan hệ dòng giữa PO–GR1/GR2–AP1/AP2 và số còn mở.

**Trạng thái cuối kỳ vọng** nếu không có giao dịch khác và hóa đơn đã ghi nhận hợp lệ:

| Chỉ tiêu | Kết quả |
|---|---:|
| Đã nhận và đã hóa đơn | 100 chiếc |
| Còn được nhận / đã nhận chưa hóa đơn | **0 / 0 chiếc** |
| Giá trị tồn | **25.000.000 đồng** |
| Số dư GR/IR liên quan PO | **0 đồng** |
| Tổng phải trả chưa thanh toán | **27.500.000 đồng** |
| Tổng thuế đầu vào mô phỏng | **2.500.000 đồng** |

Tổng AP là 27.500.000 = hai hóa đơn × 13.750.000. Không cộng thuế đầu vào vào giá trị tồn trong ví dụ này vì đã **giả định thuế được hạch toán riêng**. Nếu chính sách kế toán/thực tế thuế khác, phải thay đổi tiêu chí kỳ vọng trước khi chạy và ghi lý do.

### 7.5. Bằng chứng bắt buộc

Lưu bản PO, hai GR, hai AP, liên kết mức dòng, trạng thái “còn nhận/còn hóa đơn”, báo cáo inventory, AP subledger, GR/IR và journal GL **cả tại điểm dừng và tại trạng thái cuối**. Một ảnh chụp PO có nhãn “Completed” không đủ để chứng minh 100 chiếc đã được nhận và lập hóa đơn đúng.

## 8. Ca RETRY-03: timeout sau khi giao dịch đã được ghi

### 8.1. Dữ liệu và lỗi mô phỏng

Hệ thống bán hàng ngoài ERP gửi **hóa đơn bán đã đủ điều kiện ghi nhận theo chính sách giả định**, external invoice ID **INV-EXT-09**, cho khách CUS-LAB-01: **2 chiếc × 400.000 đồng**, giá chưa thuế **800.000 đồng**, thuế minh họa 10% là **80.000 đồng**, tổng phải thu **880.000 đồng**.

Để giữ bài lab tập trung vào idempotency, giả định hàng hóa và điều kiện ghi nhận doanh thu đã được xử lý hợp lệ; không kiểm tra xuất kho/giá vốn trong ca này. Chạy trong dataset riêng, không cộng với tồn của PART-02.

**Tình huống gây lỗi:** ERP đã lưu hóa đơn và bút toán, nhưng phản hồi về hệ thống nguồn bị mất do timeout. Bên gửi không biết đích đã ghi thành công và gửi lại **chính external ID và payload**.

### 8.2. Các kết quả phải đo

| Trước retry | Sau retry kỳ vọng |
|---|---|
| Hóa đơn nguồn INV-EXT-09 đã được gửi một lần. | Vẫn **một** hóa đơn nghiệp vụ tương ứng external ID. |
| ERP đã post hóa đơn, nhưng bên gửi nhận timeout. | ERP trả trạng thái đã xử lý/ID chứng từ cũ, hoặc thông báo trùng có thể giải quyết an toàn. |
| Một bút toán Nợ AR 880.000; Có doanh thu 800.000; Có thuế đầu ra 80.000. | Không có bút toán thứ hai làm tăng thêm AR hoặc doanh thu. |
| Có correlation ID và log timeout. | Có log retry, quan hệ external ID ↔ invoice ID, kết quả xử lý. |

Nếu giải pháp đã tạo hóa đơn thứ hai sau retry, phải ghi **FAIL**, số hóa đơn trùng, tác động AP/AR/GL, lý do và cách khôi phục trong lab. Không chỉ xóa hóa đơn trùng khỏi màn hình rồi chấm PASS khi vẫn còn bút toán hoặc log chưa được xử lý.

### 8.3. Thực hiện và chạy lại

1. Gửi hóa đơn theo cùng payload, nhưng mô phỏng lỗi **mất phản hồi sau khi ERP commit** bằng cơ chế thử nghiệm được cho phép.
2. Truy vấn ERP theo external ID, xác nhận có đúng một invoice và journal.
3. Gửi lại payload có **cùng idempotency key**, ghi response, log, số lượt retry và thời gian xử lý.
4. Truy vấn lần nữa số invoice, số journal, số dư AR và trạng thái nguồn.
5. Kiểm tra trường hợp **payload khác nhưng cùng external ID**: hệ thống cần phát hiện xung đột theo hợp đồng tích hợp, không âm thầm ghi đè chứng từ đã post.

**Phân biệt:** cùng một external ID gửi lại là xử lý trùng kỹ thuật; khách yêu cầu điều chỉnh số lượng sau khi hóa đơn phát hành là **nghiệp vụ điều chỉnh** cần chứng từ và quyền riêng. Không dùng khóa idempotency để che yêu cầu sửa hợp lệ.

## 9. Ca CUT-04: migration bị gián đoạn giữa chừng

### 9.1. Tình huống

Chuẩn bị di chuyển hai khoản công nợ phải thu còn mở từ ứng dụng cũ sang ERP mới, theo dữ liệu giả:

| Old invoice ID | Khách | Số dư chưa thu |
|---|---|---:|
| OLD-AR-001 | CUS-LAB-01 | 8.000.000 đồng |
| OLD-AR-002 | CUS-LAB-01 | 6.000.000 đồng |
| **Tổng kiểm soát** | | **14.000.000 đồng** |

Lần tải đầu tiên hoàn thành OLD-AR-001 rồi tiến trình dừng trước OLD-AR-002. Tình huống đặt ra: khi chạy lại cả lô, hệ thống có thể tạo trùng OLD-AR-001 nếu không kiểm tra trạng thái và khóa nguồn.

### 9.2. Kỳ vọng và kiểm chứng

1. Trước chạy: ERP đích không có hai khoản này; snapshot và tổng kiểm soát nguồn được lưu.
2. Sau khi dừng: ERP có **một** khoản 8.000.000 đồng hoặc trạng thái staging tương ứng theo kiến trúc; log nêu khoản thứ hai chưa xử lý.
3. Khi tiếp tục/chạy lại: hệ thống nhận biết OLD-AR-001 đã tải, chỉ hoàn thành phần còn thiếu hoặc rollback rồi nạp lại theo chiến lược đã duyệt.
4. Sau cùng: **đúng hai khoản** với tổng số dư AR **14.000.000 đồng**, có bản đồ ID cũ–mới, trạng thái và người xác nhận.
5. Kiểm soát AP/AR subledger–GL: quy tắc nạp số dư đầu kỳ phải được kế toán phê duyệt để **không ghi đôi tài khoản kiểm soát** nếu GL đã nạp số dư tương ứng.

Bảng kiểm tra:

| Phép kiểm | Kỳ vọng cuối | Dấu hiệu lỗi |
|---|---|---|
| Đếm khóa nguồn duy nhất | 2 | 3 bản ghi do OLD-AR-001 bị nạp hai lần |
| Tổng số dư AR | 14.000.000 đồng | 22.000.000 đồng nếu 8 triệu bị ghi trùng |
| Mapping ID cũ–mới | Mỗi old ID có đúng một quan hệ được chấp nhận | Một old ID trỏ tới hai khoản mở |
| Sổ phụ–GL | Khớp theo chiến lược nạp số dư | GL bị ghi đôi hoặc sổ phụ thiếu khoản |
| Log và trạng thái batch | Có thể giải thích từng bản ghi đã xử lý/chưa xử lý | Chỉ có trạng thái tổng “Completed” mà thiếu chi tiết |

**Cần ghi rõ chiến lược migration:** tải theo giao dịch có thể sinh bút toán, còn tải số dư sổ cái riêng cũng có thể ghi cùng giá trị. Phải quy định bên nào là nguồn tạo số dư kiểm soát, cách đối soát, và không tự “cân” GL bằng bút toán bổ sung chưa có căn cứ.

## 10. Lưu chứng từ, cấu hình và bằng chứng đối chiếu theo từng lần chạy

### 10.1. Quy tắc định danh và phiên bản

Một bộ bằng chứng nên có cấu trúc logic theo **case ID / platform / run ID**. Ví dụ tên tệp minh họa (không phải tệp cần tạo thêm trong thư mục bài học):

~~~text
LAB-ERP-TEST/
  DATA-01/
    A/
      RUN-A-DATA-01-R1/
        01-manifest.yml
        02-input.csv
        03-mapping-before.csv
        04-response-and-log.txt
        05-document-state.csv
        06-reconciliation.csv
        07-decision.md
      RUN-A-DATA-01-R2/
        01-manifest.yml
        02-mapping-after.csv
        03-retry-log.txt
        04-document-state.csv
        05-reconciliation.csv
        06-decision.md
    B/
      RUN-B-DATA-01-R1/
        ...
~~~

Mỗi run giữ bộ dữ liệu đầu vào, cấu hình và chứng cứ của **chính lần đó**. Không ghi đè ảnh/log lần FAIL bằng kết quả PASS. Nếu dùng hệ thống quản lý test hoặc hồ sơ điện tử thay thư mục, duy trì cùng thông tin ID và liên kết.

### 10.2. Mẫu manifest kết quả chạy

~~~yaml
case_id: DATA-01
run_id: RUN-A-DATA-01-R2
platform: "ERP A"
environment: "QA-LAB"
erp_build: "LAB-BUILD-02"
connector_version: "INT-ORD-1.3"
seed_version: "SEED-ERP-LAB-v1"
mapping_version: "MAP-v2"
accounting_rule_version: "POST-LAB-v1"
start_state_ref: "BASELINE-DATA-01-R2"
source_event_id: "SO-EXT-D01"
expected_quantity_pcs: 60
observed_quantity_pcs: 60
observed_document_count: 1
result: PASS
evidence_refs:
  - "02-mapping-after.csv"
  - "03-retry-log.txt"
  - "04-document-state.csv"
  - "05-reconciliation.csv"
approved_by_role: "Chủ quy trình bán hàng và QA"
~~~

Manifest minh họa nội dung cần ghi, không chứng minh rằng đã thật sự chạy ERP nào. Trong dự án thực, tên phiên bản, ID và vai trò phải lấy từ môi trường được thử.

### 10.3. Những gì bắt buộc giữ trong evidence pack

| Nhóm | Nội dung cụ thể | Đề phòng |
|---|---|---|
| **Input/seed** | Payload, CSV, bản sao bộ seed, thời điểm và checksum hoặc phiên bản | Không dùng dữ liệu thật chưa được phép chia sẻ. |
| **Config** | Mapping, UoM, master-data version, tài khoản, thuế giả định, quyền, workflow, cấu hình retry | Chụp đúng phiên bản đang hoạt động khi chạy, kể cả cấu hình bị thiếu. |
| **Chứng từ** | ID nguồn/đích, header, dòng, trạng thái, quan hệ tham chiếu, người tạo/duyệt | Không chỉ chụp màn hình danh sách chứng từ. |
| **Nhật ký** | Event/correlation ID, thời gian gửi/nhận/commit, mã lỗi, số lần retry | Che token, mật khẩu và dữ liệu cá nhân trong log. |
| **Kế toán** | Bút toán, kỳ, tài khoản, Nợ/Có, sổ phụ, GL, trạng thái post/đảo | Phân biệt số liệu trước và sau khi ghi sổ. |
| **Đối soát** | Số bản ghi, số dòng, lượng, giá trị, phần còn mở, chênh lệch và lý do | Dùng cùng phạm vi và thời điểm chốt giữa nguồn/đích. |
| **Chạy lại** | Đã reset hay resume; thay đổi cấu hình nào, người duyệt, kết quả retest | Không trộn các lần chạy độc lập. |
| **Kết luận** | PASS/FAIL/BLOCKED, defect, người nhận rủi ro, thời điểm ký | Không thay chữ ký nghiệp vụ bằng xác nhận của nhà triển khai. |

Một ảnh lỗi có mã đơn chưa đủ: cần log, mapping và trạng thái chứng từ để xác định **vì sao lỗi xảy ra, đã tạo tác động gì và lần chạy sau có xử lý đúng không**.

### 10.4. Tính toàn vẹn và khả năng truy xuất

Khi có điều kiện, lưu checksum (ví dụ SHA-256) của input và những tệp kết quả quan trọng để nhận biết việc sửa sau khi ký. Ghi mốc giờ kèm múi giờ và hệ thống nguồn; nhiều hệ thống ghi UTC còn người dùng nhìn giờ địa phương, dễ làm sai thứ tự sự kiện. Sử dụng kho lưu trữ có quyền truy cập, lịch sử phiên bản và chính sách giữ hồ sơ phù hợp. Không đưa mật khẩu, khóa API, số tài khoản thật hoặc thông tin cá nhân chưa được phép vào evidence pack.

## 11. Mẫu bảng đối soát có thể dùng lại

Đối soát cần bao gồm cả **trạng thái cuối** và **chuyển động trong lần chạy**, không chỉ tổng số cuối kỳ.

| Case | Điểm chốt | Chỉ tiêu | Kỳ vọng | Thực tế | Chênh lệch | Bằng chứng |
|---|---|---|---|---|---|---|
| DATA-01 | Sau R1 | Số giao dịch đã post sai | 0 | [đo] | [tính] | Log + document state |
| DATA-01 | Sau R2 | Lượng trên đơn hợp lệ | 60 PCS | [đo] | [tính] | SO line + mapping |
| PART-02 | Sau GR1/AP1 | Đã nhận | 60 PCS | [đo] | [tính] | PO + GR |
| PART-02 | Sau GR1/AP1 | GR/IR còn mở | 2.500.000 đồng Có | [đo] | [tính] | GR/IR subledger + GL |
| PART-02 | Sau GR2/AP2 | GR/IR còn mở | 0 đồng | [đo] | [tính] | GR/IR report |
| RETRY-03 | Sau retry | Số hóa đơn theo external ID | 1 | [đo] | [tính] | Invoice + log |
| RETRY-03 | Sau retry | Tổng phải thu theo ca | 880.000 đồng | [đo] | [tính] | AR subledger + GL |
| CUT-04 | Sau resume | Số khoản AR nguồn duy nhất | 2 | [đo] | [tính] | ID mapping |
| CUT-04 | Sau resume | Số dư AR mở | 14.000.000 đồng | [đo] | [tính] | AR + GL |

Các ô **[đo]** là chỗ người học điền kết quả thật; không điền trước “PASS” hoặc sao chép kỳ vọng sang cột thực tế. Khi đo số liệu tài chính, ghi **dấu Nợ/Có**, tiền tệ, pháp nhân và kỳ. Số dư 2.500.000 đồng Có và 2.500.000 đồng Nợ có cùng trị tuyệt đối nhưng là hai kết quả khác nhau.

### 11.1. Các phép kiểm tra đối soát cần ưu tiên

1. **Số lượng dòng nguồn–đích:** số đã tiếp nhận + số bị từ chối + số đang chờ = số đã gửi, khi các trạng thái loại trừ nhau theo thiết kế.
2. **Tính duy nhất:** một external document/line ID có số chứng từ mục tiêu đúng như quy tắc, kể cả sau retry.
3. **Phần còn mở:** đã đặt − đã nhận; đã nhận − đã lập hóa đơn; đã lập hóa đơn − đã thanh toán, với điều kiện đối tượng và đơn vị tính thống nhất.
4. **Đối soát kho:** tồn đầu + nhập − xuất ± điều chỉnh = tồn cuối theo SKU, kho, UoM và kỳ.
5. **Sổ phụ–GL:** số dư chi tiết theo khách/NCC/vật tư khớp tài khoản kiểm soát tương ứng sau khi giải thích giao dịch chờ.
6. **Cân đối bút toán:** tổng Nợ bằng tổng Có cho mỗi journal và số liệu ghi ở đúng tài khoản, kỳ, pháp nhân.
7. **Kiểm tra giao dịch mồ côi:** không có dòng chứng từ đã post quan trọng thiếu tham chiếu nguồn hoặc bị mất quan hệ sau migration.

Nếu chênh lệch là do **sự kiện đã tiếp nhận nhưng chưa đến hạn batch**, cần phân biệt “đang chờ hợp lệ” với “mất sự kiện”. Không đánh FAIL vì khác biệt tạm thời nằm trong SLA đã thống nhất, cũng không chấm PASS nếu quá SLA nhưng chưa đối soát.

## 12. So sánh hai nền tảng hoặc hai cấu hình ERP

### 12.1. Điều kiện so sánh công bằng

Chạy cùng case trên A và B với **cùng dữ liệu, tình huống lỗi, tiêu chí chấp nhận và điểm chốt**. Chỉ cấu hình những điều đã xác định là cần cho nghiệp vụ; ghi mọi khác biệt như cơ chế file import, API, workflow hoặc tài khoản trung gian. Chạy thử có thể gồm một vòng chuẩn bị cấu hình hợp lệ và vòng đối chứng lỗi, nhưng không âm thầm sửa B theo những lỗi vừa thấy ở A rồi chấm so sánh như điều kiện ngang nhau.

Mỗi kết quả phải ghi:

- **Hành vi nghiệp vụ:** từ chối/chờ/nhận từng phần, trạng thái chứng từ, số còn mở.
- **Tính toàn vẹn:** dữ liệu sai có bị chặn, retry có gây trùng, sổ phụ có khớp GL?
- **Khả năng truy vết:** tìm được external ID, dòng nguồn, mapping đang dùng và journal không?
- **Khả năng vận hành:** người dùng có thấy lỗi, sửa được trong quyền hạn, có runbook và cảnh báo không?
- **Nỗ lực khắc phục:** số bước thủ công, quyền đặc biệt, thời gian và kỹ năng cần thiết; không chỉ số click.
- **Bằng chứng có thể xuất:** log, báo cáo, phiên bản và chứng từ đủ cho UAT/kiểm toán không?

### 12.2. Ma trận đánh giá minh họa

| Tiêu chí | Trạng thái A | Trạng thái B | Quy tắc quyết định |
|---|---|---|---|
| DATA-01 chặn sai đơn vị | [PASS/FAIL] | [PASS/FAIL] | Không tạo số lượng sai hoặc chứng từ post không hợp lệ |
| DATA-01 retry sau mapping | [PASS/FAIL] | [PASS/FAIL] | Một đơn, đúng 60 PCS, truy được lỗi và cấu hình |
| PART-02 chứng từ mở | [PASS/FAIL] | [PASS/FAIL] | PO, GR, AP liên kết và lượng mở đúng |
| PART-02 kế toán | [PASS/FAIL] | [PASS/FAIL] | Inventory, AP, GR/IR và GL khớp theo chính sách đã chốt |
| RETRY-03 không nhân đôi | [PASS/FAIL] | [PASS/FAIL] | Một invoice, AR đúng 880.000 đồng |
| CUT-04 khôi phục migration | [PASS/FAIL] | [PASS/FAIL] | Hai AR còn mở, 14.000.000 đồng, không nạp đôi |
| Truy vết và xuất bằng chứng | [Đủ/Thiếu] | [Đủ/Thiếu] | Có phiên bản, dữ liệu nguồn, log, chứng từ và đối soát |
| Nỗ lực vận hành | [Ghi nhận] | [Ghi nhận] | Số bước, người chịu trách nhiệm, thời gian xử lý |

Đây là **mẫu trống**, không phải kết quả so sánh một sản phẩm cụ thể. Nếu một nền tảng không có GR/IR theo cùng cấu trúc, trước khi kết luận phải đối chiếu **mô hình kế toán được duyệt**; có thể dùng cách khác nhưng phải chứng minh không tạo sai lệch và vẫn đối soát được.

### 12.3. Tiêu chí bắt buộc và tiêu chí ưu tiên

**Điều kiện bắt buộc** trong lab có thể là: không ghi trùng hóa đơn/bút toán, không tự quy đổi sai đơn vị, không mất giao dịch mở, không tạo số dư lệch chưa giải thích, có kiểm soát quyền và truy vết nguồn. Nếu không đạt, phải ghi lỗi và yêu cầu phương án khắc phục trước khi chấp nhận.

**Tiêu chí ưu tiên** có thể là: ít bước sửa lỗi hơn, giao diện hướng dẫn rõ hơn, hỗ trợ giám sát tốt hơn, khả năng xuất bằng chứng nhanh và ít cần tùy chỉnh. Có thể sử dụng điểm có trọng số cho phần ưu tiên, nhưng **không lấy điểm trải nghiệm người dùng bù cho sai số dư tài chính**.

## 13. Từ phát hiện lab đến yêu cầu, lỗi và quyết định triển khai

Một defect cần đủ thông tin để tái hiện:

| Trường | Ví dụ |
|---|---|
| Defect ID | DEF-DATA-017 |
| Kịch bản/lần chạy | DATA-01 / RUN-A-DATA-01-R1 |
| Trạng thái đầu | MAP-v1 thiếu BOX, không có SO-EXT-D01 trong ERP |
| Bước gây lỗi | Gửi dòng SO-EXT-D01/10, 6 BOX |
| Kết quả kỳ vọng | Giữ ở ngoại lệ, không ghi sai tồn hoặc chứng từ post |
| Kết quả thực tế | [Ghi kết quả quan sát, không suy đoán] |
| Bằng chứng | Manifest, input, response, mapping, SO state, GL |
| Tác động và mức độ | Có thể tạo sai lượng; xác định mức rủi ro theo quy chế |
| Chủ xử lý và hạn | Nhóm dữ liệu + tích hợp, ngày được thống nhất |
| Sửa và kiểm tra lại | MAP-v2, run R2, báo cáo so sánh trước–sau |
| Quyết định | Đóng khi có retest PASS và người phù hợp ký xác nhận |

Kết quả có thể dẫn đến các hành động khác nhau:

- **Fit–gap:** cần thêm trường, workflow hoặc quy tắc kiểm soát chưa đáp ứng.
- **Thiết kế tích hợp:** cần idempotency, retry an toàn, dashboard lỗi hoặc mapping rõ hơn.
- **Quản trị dữ liệu:** cần chuẩn hóa mã/UoM, chủ sở hữu và luồng phê duyệt sửa.
- **Migration/cutover:** cần checkpoint, restart logic, số kiểm soát và quy trình quyết định no-go.
- **SIT/UAT:** thêm ca lỗi hoặc giao dịch từng phần vào bộ hồi quy.
- **Hypercare:** bổ sung cảnh báo và runbook xử lý, gồm người trực và thời hạn đối soát.

Một kịch bản lỗi **chỉ được coi là đã khắc phục** khi có bằng chứng chạy lại theo dữ liệu và phiên bản đã ghi, không chỉ vì nhóm phát triển báo “đã sửa”.

## 14. Những lỗi phương pháp làm mất giá trị của lab

| Lỗi thực hiện | Tác động | Cách tránh |
|---|---|---|
| Không reset hoặc không ghi trạng thái đầu | Không biết phát sinh trùng từ lần nào | Snapshot/seed, run ID và bảng baseline trước mỗi lượt |
| So sánh hai ERP trên dữ liệu hoặc thời điểm chốt khác nhau | Kết luận thiếu công bằng | Cố định dữ kiện, kỳ, phạm vi; ghi khác biệt hợp lệ |
| Chỉ lưu ảnh thông báo thành công | Không chứng minh sổ phụ và chứng từ đúng | Lưu ID, dòng, trạng thái, log và đối soát |
| Ghi đè kết quả FAIL bằng PASS | Mất đường kiểm toán và nguyên nhân | Giữ R1/R2, phiên bản mapping, quyết định riêng |
| Mặc định nhập thành công = giao dịch chính xác | Có thể nhân đôi hoặc sai tài khoản | Kiểm tra ID, lượng, giá trị, quan hệ chứng từ và GL |
| Hóa đơn từng phần làm PO tự đóng | Mất nghĩa vụ còn nhận hoặc còn hóa đơn | Kiểm tra riêng từng đại lượng còn mở |
| Retry dùng ID mới | Đánh đồng thử lại kỹ thuật với giao dịch mới | Giữ external/event ID và dùng quy tắc idempotency |
| Đối soát chỉ tổng số | Bỏ sót sai theo khách, SKU, kho hoặc dòng | Kiểm tra tổng kiểm soát và chi tiết theo khóa |
| Chọn tài khoản/thuế giả định nhưng không công bố | Người đọc tưởng là chuẩn kế toán áp dụng mọi nơi | Ghi rõ giả định, chính sách và người ký |
| Kịch bản tạo lỗi trên production | Rủi ro dữ liệu và giao dịch thật | Dùng môi trường cô lập, dữ liệu mẫu và quyền thích hợp |
| Thiếu người nghiệp vụ xác nhận | Test có thể đúng kỹ thuật nhưng sai quy trình | Kế toán, kho, bán hàng kiểm tra phần thuộc trách nhiệm |

## 15. Bài tập tự thực hành

**Đề bài giả định:** người học có hai giải pháp ERP A và B trong môi trường QA với cùng dữ liệu đã chuẩn hóa. Trong ca **PART-LAB-X**, đơn mua đặt **80 chiếc vật tư M**, giá **150.000 đồng/chiếc chưa thuế**. Kho nhận **50 chiếc**; nhà cung cấp chỉ lập hóa đơn **35 chiếc**. Thuế mô phỏng 10%, giả định áp dụng kê khai thường xuyên, tài khoản GR/IR, thuế đầu vào ghi riêng và không có chênh giá. Khi retry từ hệ thống ngoài, sự kiện hóa đơn có cùng external ID được gửi **hai lần** do timeout sau lần gửi đầu. Chưa có thanh toán.

Yêu cầu:

1. Định nghĩa một **run ID**, trạng thái seed và các trường cấu hình tối thiểu phải ghi.
2. Tính số lượng **chưa nhận**, **đã nhận chưa hóa đơn**, giá trị tồn, GR/IR còn mở và số dư AP khi hóa đơn được ghi đúng **một lần**.
3. Nêu trường hợp nếu ERP post hai hóa đơn do retry, tổng AP sai sẽ thành bao nhiêu và phải lưu bằng chứng gì để kết luận FAIL?
4. Viết danh sách ít nhất sáu loại bằng chứng phải lưu tại điểm dừng và sau khi xử lý retry.
5. Đề xuất cách chạy lại để chứng minh hệ thống không còn tạo trùng, đồng thời giữ được kết quả lỗi ban đầu.

### Hướng dẫn tự đối chiếu

**Tính theo dữ kiện:** chưa nhận = 80 − 50 = **30 chiếc**; đã nhận chưa hóa đơn = 50 − 35 = **15 chiếc**. Tồn đã nhận = 50 × 150.000 = **7.500.000 đồng**. Hóa đơn chưa thuế = 35 × 150.000 = **5.250.000 đồng**; thuế giả định = **525.000 đồng**; AP đúng = **5.775.000 đồng**. GR/IR còn mở = 7.500.000 − 5.250.000 = **2.250.000 đồng Có**.

Nếu retry tạo **hai hóa đơn hoàn toàn giống nhau** và đều ghi AP thì tổng AP từ hai lần có thể thành **11.550.000 đồng**, vượt đúng **5.775.000 đồng** so với kỳ vọng. Ngoài ra GR/IR có thể bị ghi Nợ quá mức hoặc có bút toán trung gian khác, tùy cơ chế; phải so từng journal và không tự giả định chỉ sai AP. Đây là **lỗi cần điều tra/đảo đúng quy trình trong lab**, không phải tình trạng hợp lệ.

Bộ bằng chứng cần có: input và external ID, seed/số dư ban đầu, phiên bản ERP–connector–mapping, PO/GR/AP theo dòng, log timeout/retry, số hóa đơn đích, journal, đối soát GR/IR–AP–GL và phiếu defect. R2 phải ghi thay đổi đã áp dụng, cách reset hoặc phục hồi, kết quả retry với **cùng external ID** và xác nhận chỉ có một tác động ghi sổ. Không được sửa kỳ vọng sau khi thấy kết quả.

## 16. Checklist nghiệm thu và bàn giao bài lab

- [ ] Mục tiêu, phạm vi, người xác nhận và tiêu chí PASS của từng ca đã rõ.
- [ ] Có môi trường thử cô lập, dữ liệu giả định được phép dùng và phương án reset/resume.
- [ ] Cùng seed, master data, luật định khoản và điểm chốt được ghi cho các lần đối chứng.
- [ ] Mỗi case và mỗi run có ID riêng, phiên bản ERP/connector/config và thời gian cụ thể.
- [ ] Kịch bản có cả dữ liệu lỗi, chứng từ từng phần và ít nhất một trường hợp retry.
- [ ] Đã lưu input, mapping, log, response, trạng thái chứng từ, dòng và liên kết nguồn–đích.
- [ ] Đã kiểm tra lượng/giá trị còn mở, số dư kho, AR/AP, GR/IR và GL theo đúng phạm vi.
- [ ] Có kiểm tra chống trùng và không làm mất phần còn mở khi khắc phục/chạy lại.
- [ ] Kết quả R1 và R2 được lưu độc lập; mọi thay đổi cấu hình có người duyệt.
- [ ] Đối soát có cột kỳ vọng, thực tế, sai lệch, nguyên nhân và bằng chứng.
- [ ] Mọi FAIL/BLOCKED có defect, mức độ, chủ xử lý, retest và tiêu chí đóng.
- [ ] Khi so sánh hai nền tảng, đã xem xét khác biệt hợp lệ về workflow, batch và định khoản.
- [ ] Chủ nghiệp vụ, kế toán, CNTT và QA đã xác nhận phần chứng cứ thuộc trách nhiệm của mình.
- [ ] Phát hiện được chuyển vào fit–gap, integration, migration, SIT/UAT và runbook nếu cần.
- [ ] Hồ sơ được lưu có kiểm soát, không chứa bí mật hoặc dữ liệu cá nhân chưa được phép.

**Kết quả quan trọng nhất của bài lab** là một bộ bằng chứng có thể tái hiện: từ dữ liệu và cấu hình ban đầu, qua lỗi hoặc giao dịch dở dang, đến chứng từ, bút toán, đối soát và lần chạy lại. Nhờ đó, nhóm triển khai ERP có cơ sở quyết định giải pháp nào thực sự đáp ứng yêu cầu, phát hiện rủi ro trước go-live và chứng minh việc khắc phục bằng dữ liệu thay vì chỉ bằng lời mô tả.

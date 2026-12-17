# Điều tra vị trí kho đã đổi nhưng kho nguồn chưa giảm tồn sau một xác nhận bị thiếu

## 1. Bối cảnh và mục tiêu

Trong vận hành kho, nhân viên có thể quét mã hàng và chọn vị trí đích mới trên thiết bị RF/Fiori; một màn hình hiển thị “đã chuyển vị trí” nhưng báo cáo tồn tại **ô kho nguồn** vẫn giữ nguyên số lượng. Nếu người xử lý chỉ nhìn địa chỉ đích trên giao diện hoặc dùng chứng từ điều chỉnh tồn ngay, nguy cơ xuất hiện **tồn ảo, ghi nhận hai lần, sai lệch hàng thực tế so với sổ kho** rất cao.

Bài học thuộc chương **Đối chiếu tồn kho**, phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là **điều tra chuyển vị trí (bin-to-bin) và một bước xác nhận warehouse task/transfer order bị thiếu**, có xét tương tác giữa Inventory Management (MM-IM), SAP Warehouse Management (LE-WM) hoặc Extended Warehouse Management (SAP EWM) và các hệ thống thực thi đi kèm.

Sau bài này, người học có thể:

1. Phân biệt **địa chỉ đích dự kiến**, thao tác vật lý và **chứng từ xác nhận đã thực sự cập nhật lượng tồn**.
2. Xác định đối tượng chuyển kho đang dùng: **storage bin, storage location, warehouse task, transfer order, goods movement**.
3. Dựng lại chuỗi sự kiện và tìm xác nhận thiếu, xác nhận một phần, lỗi tích hợp hoặc lỗi đọc báo cáo.
4. Cân bằng lượng tồn nguồn, đích và hàng trung gian trên cùng tập điều kiện; tránh kết luận sai vì khác thời điểm, batch hoặc đơn vị tính.
5. Đề xuất xử lý có bằng chứng, kiểm chứng sau sửa và ghi nhận tình huống kiểm thử chức năng.

> **Phạm vi sản phẩm:** LE-WM, SAP EWM embedded/decentralized và các phiên bản S/4HANA có quy trình và màn hình khác nhau. “Warehouse task” (WT) là thuật ngữ phổ biến trong EWM, “transfer order” (TO) phổ biến trong LE-WM; không coi đây là cùng một loại chứng từ có cùng trạng thái, bước xác nhận và cách cập nhật tồn ở mọi hệ thống. Tên giao dịch và màn hình dưới đây là điểm gợi ý để kiểm chứng trong hệ thống đã triển khai.

## 2. Trước hết xác định: “vị trí kho đã đổi” là thông tin nào?

Một hàng có thể “đổi vị trí” ở ít nhất bốn cấp:

| Cấp thông tin | Ví dụ | Điều người dùng nhìn thấy | Điều có thể kết luận |
|---|---|---|---|
| **Trường đích dự kiến trên tác vụ** | WT từ A-01 sang B-05 | Destination bin đã thành B-05 | Mới biết **kế hoạch chuyển đến đâu**; chưa biết đã thực hiện |
| **RF/MES/WMS thao tác tại hiện trường** | Người vận hành quét B-05 | Thiết bị thông báo đã quét hoặc lưu thao tác | Có bằng chứng thao tác, nhưng phải kiểm tra server **đã nhận và xác nhận** chưa |
| **Tồn chi tiết trong kho theo bin/quant/HU** | Stock/bin monitor nguồn A-01, đích B-05 | Số lượng tồn kho tại từng bin | Có thể xác định stock kho **đã đổi**, nếu cùng thời điểm và cùng stock identity |
| **Tồn MM-IM theo plant/storage location** | P01 / 0001 | Số lượng tổng tại storage location | Không chứng minh luồng bin-to-bin đã hoàn tất; chuyển bin nội bộ thường không làm đổi tổng IM |

**Đừng đồng nhất storage location (SLoc) và storage bin.** Storage location là đơn vị quản lý tồn kho của MM-IM trong plant; storage bin là địa chỉ lưu trữ bên trong warehouse. Di chuyển từ **bin A-01 sang B-05 trong cùng SLoc** thường chỉ thay phân bố tồn trong WM/EWM, không nhất thiết tạo material document hay bút toán FI. Ngược lại, chuyển giữa hai **storage locations** có thể phát sinh goods movement và các bước xử lý tồn chuyển, tùy quy trình.

Phân biệt thêm:

- **Stock type/category:** unrestricted-use, quality inspection, blocked, stock in transfer, tồn theo dự án/sales order hoặc stock category nội bộ EWM. Hai số cùng material nhưng khác loại stock chưa chắc được cộng trực tiếp.
- **Batch/serial number/HU:** một material có thể tồn dưới nhiều batch, serial hoặc handling unit; khi di chuyển một HU phải đối soát cả ID và lượng nằm trong HU.
- **Available stock và physical/book stock:** số lượng sẵn cho phân bổ có thể trừ reservations/warehouse tasks; khác với lượng tồn đã ghi sổ.
- **Planned quantity, confirmed quantity và open quantity:** lượng dự kiến, lượng xác nhận và lượng còn mở có thể cùng xuất hiện trên một màn hình nhưng không có cùng ý nghĩa.

### 2.1. Ba câu hỏi mở đầu điều tra

1. “Vị trí đã đổi” là **chỉ trường destination bin** của WT/TO, hay **stock quantity tại bin đích đã tăng** trên báo cáo tồn đã xác nhận?
2. “Kho nguồn chưa giảm” là **source bin**, **source storage location**, hay **báo cáo ERP chưa cập nhật**? Nguồn số đó có cùng timestamp và bộ lọc với số ở đích không?
3. “Thiếu một xác nhận” là **chưa confirm bước lấy hàng**, **chưa confirm bước cất hàng**, **thiết bị không gửi xác nhận về server**, hay **đã confirm ở WMS nhưng thông điệp tích hợp chưa hoàn tất**?

Ba câu trả lời này quyết định nhánh xử lý. **Không mặc định rằng thiếu một lần confirm là nguyên nhân trực tiếp làm đích tăng tồn trong khi nguồn không giảm**: một xác nhận chuyển bin đơn bước thường phải làm biến động nguồn và đích theo tính toàn vẹn giao dịch. Nếu báo cáo tồn đã xác nhận thật sự tăng ở đích mà nguồn giữ nguyên, cần tìm thêm chứng từ, luồng hai bước, lệch thời điểm hoặc lỗi tích hợp.

## 3. Các luồng chứng từ phải phân biệt

### 3.1. Chuyển bin trong cùng khu vực kho

Trong EWM, người vận hành có thể thực hiện một **warehouse task (WT)** từ source bin đến destination bin. Trạng thái tác vụ thay đổi từ **open** sang **confirmed/completed** khi được xác nhận thành công theo quy trình. Việc nhập destination bin hay quét barcode có thể là một phần của bước làm việc và **chưa bảo đảm tác vụ đã được confirm**.

Trong LE-WM, **transfer order (TO)** mô tả việc di chuyển stock giữa storage bins; một số cấu hình cho phép xác nhận riêng bước **stock removal** và **putaway**. Khi chuyển qua **interim storage type/bin**, lượng tồn có thể tạm ở vị trí trung gian trước khi hoàn tất vào đích.

| Thời điểm | Chứng từ/vị trí có thể xuất hiện | Phải xem |
|---|---|---|
| Tạo tác vụ | Source A-01, destination B-05, quantity 30 | WT/TO đã tạo, còn open; ngày và người tạo |
| Pick/removal | Hàng vật lý rời nguồn; có thể có xác nhận removal trong quy trình nhiều bước | Confirmation cho bước nguồn đã ghi nhận chưa; stock có vào interim? |
| Putaway | Hàng đến đích, nhân viên quét bin/HU | Confirmation bước đích đã ghi nhận trên server chưa |
| Hoàn tất | Các bước liên quan đã confirmed, tồn chi tiết được cập nhật | Source/target/interim stock, status history, lỗi giao tiếp |

**Không có một thứ tự cập nhật cố định cho tất cả hệ thống.** Ở luồng một bước, việc thiếu xác nhận cuối thường khiến WT còn open và stock logic vẫn ở nguồn; nếu nhân viên đã để hàng ở đích ngoài đời, có **lệch vật lý với hệ thống**. Ở luồng nhiều bước, cần truy cả các WT/TO con và vị trí trung gian. Nếu cả source và destination đều đã được cộng/giữ như stock xác nhận, đó là dấu hiệu cần kiểm tra sâu, không phải kết quả mặc định “bình thường” của missing confirmation.

### 3.2. Chuyển storage location ở mức MM-IM

Nếu nguồn và đích là **hai storage locations khác nhau**, thao tác có thể dùng goods movement theo mô hình đã cấu hình. Ví dụ thường gặp:

| Luồng MM-IM | Movement type tham khảo | Ý nghĩa |
|---|---|---|
| Chuyển SLoc một bước, cùng plant | **311** | Giảm nguồn và tăng đích trong một lần hạch toán chuyển kho theo phạm vi phù hợp |
| Chuyển SLoc hai bước, cùng plant | **313** và **315** | Chuyển khỏi nơi nguồn sang trạng thái chuyển, sau đó nhận vào nơi đích |
| Đảo/chỉnh chuyển | Theo chứng từ và movement type tương ứng | Phải dựa trên **document reference** thực tế; không tự chọn mã điều chỉnh |

Các mã chỉ để định hướng phân tích; thay đổi stock type, plant, batch hoặc luồng STO có thể dùng mã khác. Khi chuyển một bước 311 đã post thành công thì hai phía MM-IM cùng phải phản ánh giao dịch theo logic của material document. Nếu chỉ một báo cáo thay đổi, cần kiểm tra bộ lọc, thời điểm hoặc tích hợp. Với 313/315 phải cộng đúng **stock in transfer** vào phương trình tổng khi chưa nhận đủ về đích.

### 3.3. Quan hệ WMS/EWM với ERP và sổ cái

Một chuyển bin nội bộ không phải lúc nào cũng dẫn đến posting trong MM-IM; không có material document mới **không đồng nghĩa WT thất bại**. Ngược lại, movement ảnh hưởng storage location/stock ownership/valuation cần được đối soát với material document và, khi có định giá, financial/accounting document.

Nếu EWM nằm trên hệ thống phân tán hoặc có các giao tiếp bất đồng bộ, **thời điểm WMS xác nhận khác thời điểm ERP nhận thông điệp**. Cần kiểm tra queue/message, lỗi post và trạng thái tích hợp theo landscape. Không xác nhận lại cùng một WT hoặc tạo thêm GI/GR thủ công chỉ vì ERP chưa cập nhật trong một khoảnh khắc.

## 4. Phép cân bằng tồn để phát hiện sai lệch

Để điều tra **một material, một batch, một stock type, cùng UoM và phạm vi kho**, đặt:

- \(S_0\): tồn tại source bin trước khi chuyển;
- \(D_0\): tồn tại destination bin trước khi chuyển;
- \(T_0\): tồn tại bin/trạng thái trung gian trước khi chuyển;
- \(q\): lượng cần chuyển;
- \(S_1,D_1,T_1\): tồn tương ứng sau giao dịch tại cùng một mốc kiểm tra.

Nếu chỉ chuyển vị trí, không có giao dịch độc lập khác và không có hao hụt đã ghi nhận:

\[
S_0+D_0+T_0=S_1+D_1+T_1
\]

Các tình huống chuẩn hóa:

| Trạng thái nghiệp vụ | Nguồn | Đích | Trung gian | Cách hiểu |
|---|---:|---:|---:|---|
| Chưa xác nhận chuyển đơn bước | \(S_0\) | \(D_0\) | \(T_0\) | Destination **có thể đã điền**, tồn chưa chuyển |
| Đã chuyển đơn bước | \(S_0-q\) | \(D_0+q\) | \(T_0\) | Nguồn giảm, đích tăng cùng lượng |
| Đã lấy khỏi nguồn, chờ cất vào đích | \(S_0-q\) | \(D_0\) | \(T_0+q\) | Hàng nằm trên đường/trong interim theo quy trình hai bước |
| Đích đã tăng \(q\) nhưng nguồn chưa giảm | \(S_0\) | \(D_0+q\) | \(T_0\) | Tổng tăng \(q\): **bất thường nếu các số thật sự cùng scope** |

**Phạm vi bảo toàn phải đầy đủ:** nếu có hàng từ kho thứ ba, nhập PO, xuất bán, đảo chứng từ, thay stock type, batch split hoặc quality posting trong cùng khoảng thời gian, các biến động đó cần được đưa vào phương trình hoặc lọc tách trước khi kết luận. Không cộng hai báo cáo khác thời điểm rồi gọi đó là “nhân đôi tồn”.

### 4.1. Ví dụ định lượng xuyên suốt: yêu cầu chuyển 30 chiếc

Doanh nghiệp dùng warehouse **WH01**, plant **P01**, storage location **0001**, material **MAT-100**, batch **B2401**, đơn vị **EA**, cùng stock category dùng được. Tồn được ghi nhận tại **09:00 ngày D**:

| Địa điểm | Tồn trước giao dịch (EA) |
|---|---:|
| Bin nguồn **A-01** | 120 |
| Bin đích **B-05** | 15 |
| Bin trung gian liên quan | 0 |
| **Tổng** | **135** |

Một warehouse task có mục tiêu **chuyển 30 EA từ A-01 sang B-05**. Với luồng một bước hoàn tất đúng, kỳ vọng:

| Địa điểm | Trước | Biến động kỳ vọng | Sau xác nhận |
|---|---:|---:|---:|
| A-01 | 120 | −30 | **90** |
| B-05 | 15 | +30 | **45** |
| Trung gian | 0 | 0 | **0** |
| **Tổng** | **135** | **0** | **135** |

Giả sử nhân viên thấy trên thiết bị RF: “Destination bin = B-05”, nhưng báo cáo nguồn vẫn **120**. Có hai khả năng rất khác nhau cần tách:

**Nhánh A — Chỉ địa chỉ đích đã thay, chưa post số lượng:**

- Warehouse task vẫn **open/not confirmed**; stock monitor tại **09:10** cho thấy nguồn **120**, đích **15**, trung gian **0**.
- Tổng vẫn **135**. Đây là **tác vụ chưa xác nhận**, chưa có bằng chứng trùng số lượng trong sổ kho. Nếu 30 EA đã được đặt vật lý tại B-05 thì hệ thống và hiện trường lệch nhau: cần truy nhận dạng HU/batch, quét xác nhận và điều kiện task.
- Lời kết luận phù hợp: “Đích trên task/RF đã chọn; **số tồn không đổi vì xác nhận chưa hoàn tất**.” Không được cộng 30 EA vào B-05 bằng kiểm kê điều chỉnh rồi giữ A-01 nguyên số.

**Nhánh B — Tồn xác nhận ở đích đã thật sự tăng:**

- Sau khi cố định bộ lọc và timestamp, stock monitor cho thấy nguồn **120**, đích **45**, trung gian **0**; tổng **165**.
- Chênh tổng là **+30 EA** so với 135 trước chuyển. Đây là **sai lệch bảo toàn** cần truy cả chứng từ tăng ở B-05 và lý do không giảm A-01. Không được quy kết hoàn toàn do thiếu một confirm nếu chưa kiểm chứng cơ chế ghi stock.
- Có thể hai màn hình đang ở các mốc khác nhau; lệnh nhập hoặc điều chỉnh độc lập đã cộng đích; hoặc một thông điệp tích hợp/xử lý ngoại lệ sai tạo duplicate. Chỉ khi chứng cứ khẳng định cùng scope, cùng thời điểm và không có nghiệp vụ khác mới xem đây là tồn ghi sổ bất thường thật.

**Nhánh C — Đang ở trạng thái chuyển nhiều bước:**

- Nguồn **90**, đích **15**, trung gian **30**, tổng **135**. Đây có thể là trạng thái **đã remove khỏi nguồn nhưng chưa putaway** theo thiết kế, không phải mất 30 EA.
- Tìm WT/TO của bước tiếp theo và xác nhận thiếu ở **đích**, thay vì tìm lỗi “nguồn chưa giảm”.

## 5. Dấu vết cần thu thập trước khi sửa

| Nhóm bằng chứng | Thông tin tối thiểu | Dùng để kết luận |
|---|---|---|
| **Phiên giao dịch** | Timestamp, timezone, user, thiết bị RF, warehouse, process, task/TO ID | Truy đúng lần thao tác và quy trình |
| **Warehouse task/TO** | Source/dest bin, quantity, UoM, open/confirmed quantity, status, confirmation timestamp/user | Tìm **bước xác nhận thiếu** và thao tác một phần |
| **Stock identity** | Material, plant, SLoc, warehouse, batch, stock type, owner/special stock, HU, serial nếu áp dụng | Bảo đảm số nguồn/đích cùng đối tượng |
| **Stock snapshot** | Tồn nguồn, đích, interim trước/sau và thời điểm của từng báo cáo | Kiểm tra phương trình bảo toàn |
| **Movement references** | Material document, year/item, movement type, posting date, reversal reference nếu có | Phân biệt chuyển MM-IM với chuyển bin |
| **Thiết bị và tích hợp** | RF transaction log, response/server acknowledgement, queue/message status, correlation ID | Biết quét thành công trên client nhưng server chưa commit hay không |
| **Hiện trường** | Vị trí vật lý, HU label, seal, đếm lại 30 EA, ảnh/thông tin người chứng kiến | Xác định hàng đang ở nguồn, đích hay trên đường |
| **Kế toán (khi liên quan)** | Valuation area, material/accounting document, giá trị trước/sau | Xác nhận có hay không tác động FI/CO |

Không công bố ảnh chứa mã lô, số chứng từ hay thông tin nhân sự vượt quyền xử lý. Giữ bằng chứng đủ để người khác **tái hiện được** nhưng tuân thủ quy định truy cập tại doanh nghiệp.

### 5.1. Khóa mốc thời gian trước khi so sánh

Giả sử source stock chụp **09:03**, destination stock chụp **09:10** trong lúc warehouse vẫn làm việc: phép cộng hai số đó **không phải snapshot thống nhất**. Hãy ghi timestamp xuất báo cáo, số chứng từ và lịch sử giao dịch từ 09:03 đến 09:10; nếu cần, lấy lại cùng một mốc hoặc dựng bảng chuyển động theo trình tự thời gian.

Tương tự, khác biệt giữa **document date**, **posting date** và **time confirmed** có thể khiến báo cáo ngày hôm nay và báo cáo tồn hiện tại khác nhau. Dùng một chính sách cut-off rõ ràng khi đối soát.

## 6. Quy trình điều tra từng bước

### Bước 1 — Khoanh vùng sự cố và bảo toàn bằng chứng

Ghi **warehouse, plant, SLoc, material, batch, HU, source bin, destination bin, quantity, task ID, thời gian** và người thực hiện. Thông báo điều phối kho tránh **thao tác lặp trên cùng HU/lượng hàng** khi chưa xác định trạng thái; không mặc định phải dừng cả warehouse. Lưu hình màn hình hiện tại và log/status trước khi thay đổi.

Một câu ghi nhận sự cố đủ chi tiết:

> Tại WH01/P01/0001, MAT-100 batch B2401, nhân viên đã quét B-05 cho tác vụ chuyển 30 EA từ A-01 vào 09:06; báo cáo A-01 lúc 09:10 vẫn 120 EA; chưa xác định task đã được server confirm hay chưa.

Ghi rõ điều **đã quan sát** và điều **đang nghi ngờ**; tránh ghi ngay “SAP nhân đôi tồn” khi chưa có stock snapshot.

### Bước 2 — Xác định đúng nghiệp vụ gốc

Mở task/TO bằng **ID gốc** và document reference. Trả lời:

- Di chuyển chỉ giữa hai **storage bins** cùng SLoc, hay có MM transfer giữa **SLocs/plants**?
- Hàng di chuyển trực tiếp hay qua **staging/interim bin**, picking/putaway hoặc process step liên hoàn?
- Task được tạo từ manual warehouse move, warehouse request, replenishment, inbound putaway, production staging hay outbound picking?
- Có **handling unit** hoặc batch split? Task là lượng hàng trong HU, hay chỉ một phần HU?
- Chức năng yêu cầu **một lần xác nhận** hay **hai bước xác nhận**?

Mục đích là kiểm tra đúng bộ chứng từ. Nếu có hai WT tạo cho hai chặng, không được kết luận chặng thứ nhất chưa làm chỉ vì task của chặng thứ hai còn open.

### Bước 3 — Đọc trạng thái xác nhận ở cấp item, không chỉ cấp header

Xem **planned, confirmed, remaining quantity**, status của từng item/step, người và thời gian confirm, exception code, cancellation/reversal liên quan. Với một số luồng, header có thể thể hiện “partially confirmed” dù một item đã hoàn thành và item khác chưa.

| Phát hiện | Cách hiểu ban đầu | Câu hỏi cần kiểm chứng |
|---|---|---|
| Task ở trạng thái **open**, chưa có confirmed quantity | Chưa có xác nhận thành công theo hệ thống | Hàng đã chuyển vật lý chưa? RF đã gửi server acknowledgement chưa? |
| Task **partially confirmed** | Một phần lượng hoặc một số bước đã làm | Còn open bao nhiêu; có split task hoặc exception? |
| Source removal chưa confirm, putaway record có thông tin B-05 | Có thể chỉ là **đích dự kiến** hoặc bước nhập trước | Có chứng cứ stock đích thật sự tăng chưa? |
| Task báo confirmed nhưng source bin không đổi | Có thể sai ID stock, report stale hoặc transaction khác | Cùng batch/HU/status/date chưa; có source task khác không? |
| Task confirmed trong EWM, ERP chưa đổi SLoc | Có thể chuyển bin không cần IM posting; nếu cần IM có thể chậm tích hợp | Nghiệp vụ này có yêu cầu MM posting hay không? Queue đang ở trạng thái nào? |
| Task canceled, nhưng hàng vật lý ở đích | Lệch hiện trường và sổ sau khi hủy task | Hủy khi nào, ai hủy, hàng phải được xác nhận hoặc hoàn nguyên theo quy trình nào? |

### Bước 4 — Đối chiếu nguồn, đích, trung gian tại cùng thời điểm

Dùng màn hình stock monitor theo **bin, material, batch, stock type, HU, UoM**. Ví dụ ở môi trường EWM, công cụ theo dõi thường gặp là **/SCWM/MON**; ở LE-WM có các báo cáo **bin stock/quant/transfer order** phù hợp; ở MM-IM có **MMBE**, **MB52** hoặc các app Fiori tồn kho tương đương. Các tên là gợi ý, quyền và đường dẫn thực tế phụ thuộc landscape.

Không cộng **tồn MM-IM ở storage location** với **tồn EWM tại các bins** vì đó có thể là hai cách nhìn **cùng một lượng hàng**. Hãy đối chiếu **tổng chi tiết EWM/WM** với **tổng MM-IM** như hai lớp báo cáo riêng.

Đối với task 30 EA tại WH01, bảng đối chiếu nên có dạng:

| Khóa đối soát | Trước chuyển | Hiện tại tại cùng cut-off | Chênh lệch | Bằng chứng |
|---|---:|---:|---:|---|
| A-01, MAT-100/B2401, usable stock | 120 | ... | ... | Warehouse stock report |
| B-05, MAT-100/B2401, usable stock | 15 | ... | ... | Warehouse stock report |
| Transit/interim cùng stock identity | 0 | ... | ... | Interim stock/WT history |
| **Tổng đúng phạm vi** | **135** | ... | ... | Đối chiếu movement |

Nếu hai nơi thuộc **stock type khác nhau**, phải bổ sung các hàng xuất hiện do chuyển loại stock để tổng đúng. Nếu có **goods receipt/goods issue hợp lệ** trong khoảng, ghi riêng các dòng tăng/giảm độc lập.

### Bước 5 — Dựng lịch sử giao dịch theo số chứng từ

Không dựa vào lời kể “đã quét xong”. Sắp xếp các sự kiện theo timestamp và document ID:

| Mốc minh họa | Sự kiện | Bằng chứng kỳ vọng | Cách diễn giải |
|---|---|---|---|
| 09:00 | Lấy stock snapshot | A-01=120; B-05=15 | Baseline 135 EA |
| 09:02 | Tạo WT/TO chuyển 30 EA | Task ID, source/dest, qty | Mới tạo ý định chuyển |
| 09:06 | RF quét đích B-05 | Client event, thiết bị, user | Có thao tác hiện trường |
| 09:07 | Gửi yêu cầu confirm | Request/correlation ID | Kiểm tra server đã nhận chưa |
| 09:07–09:09 | Server xử lý/ghi nhận | Confirmation ID, status và stock event | Chứng cứ quan trọng để khẳng định đã post |
| 09:10 | Kiểm tra nguồn/đích | Báo cáo cùng khóa lọc | So với expected 90/45 |

Nếu không thấy **server-side confirmation** nhưng RF có thông báo cục bộ, phải kiểm tra network/offline queue/timeout và server response; thiết bị có thể chưa gửi hoặc chưa nhận thành công. Ngược lại, nếu server đã xác nhận, giao diện thiết bị mất phản hồi **không có nghĩa giao dịch thất bại**; phải đọc trạng thái server trước khi thử lại.

### Bước 6 — Kiểm tra chứng từ MM và khoảng trễ tích hợp khi có liên quan

Chỉ làm bước này nếu quy trình đòi MM movement, đổi storage location hoặc có tích hợp ERP↔EWM:

1. Tìm **material document** qua reference của nghiệp vụ; ở SAP GUI có thể dùng danh sách chứng từ như **MB51** hoặc chức năng hiển thị material document, ở Fiori dùng app tương ứng.
2. Xác định movement type, posting date, material/year/item, nguồn/đích, quantity, **reversal reference** và trạng thái thành công.
3. Với luồng hai bước 313/315, xem stock chuyển trước khi xem lượng đã nhận về đích.
4. Nếu hệ thống dùng đồng bộ/bất đồng bộ hoặc queue (ví dụ các màn hình giám sát qRFC như **SMQ1/SMQ2** ở landscape phù hợp), kiểm tra trạng thái lỗi, message ID và quy tắc retry. Không tự chạy lại message thiếu kiểm soát vì có thể phát sinh giao dịch lặp.
5. Đối chiếu kết quả kho và ERP sau khi thông điệp được xử lý; không coi lỗi queue là nguyên nhân nếu thực tế chỉ có một chuyển bin nội bộ không liên quan IM.

Nếu chuyển bin cùng stock category/SLoc và không làm thay đổi định giá, thông thường **không có bút toán FI mới**. Sự thiếu vắng FI document khi đó là **đúng bản chất nghiệp vụ**, không phải dữ liệu bị mất.

### Bước 7 — Xác minh hiện trường có kiểm soát

Tổ trưởng kho kiểm tra **hàng thực đang ở đâu**, số HU, batch, nhãn, lượng đã đặt tại đích, hàng trong xe/trung gian và lượng ở nguồn. Nếu cần kiểm đếm, thực hiện theo quy trình inventory/stock verification của doanh nghiệp, lưu người chứng kiến và thời điểm.

Ví dụ RF quét B-05 nhưng còn nguyên 30 EA ở A-01: không được xác nhận task như thể hàng đã chuyển. Nếu 30 EA đã ở B-05 nhưng hệ thống còn open, giải pháp có thể là hoàn tất **xác nhận gốc hợp lệ** sau khi kiểm tra đủ điều kiện. Cả hai trường hợp đều bắt đầu từ **chứng cứ vật lý**.

### Bước 8 — Phân loại nguyên nhân trước khi đề xuất sửa

| Nhóm nguyên nhân | Tín hiệu xác nhận | Hướng xử lý |
|---|---|---|
| **Thiếu xác nhận nguồn/đích** | WT/TO còn open hoặc bước removal/putaway chưa confirm; stock giữ ở vị trí cũ/trung gian | Xác minh vật lý và hoàn tất đúng bước/task khi hợp lệ |
| **Chỉ cập nhật địa chỉ dự kiến** | Destination field đã đổi nhưng qty confirmed=0, stock tại đích chưa tăng | Hoàn tất hoặc hủy/chỉnh task theo thực tế, không điều chỉnh stock tùy ý |
| **Partial confirmation** | Lượng confirmed nhỏ hơn planned, có open quantity | Điều tra phần còn lại; confirm phần đúng hoặc tách/sửa task hợp lệ |
| **Lỗi/độ trễ RF hoặc tích hợp** | Có event client, thiếu server commit; hoặc EWM đã post nhưng interface ERP chờ | Xử lý queue/message hoặc RF failure theo log và cơ chế chống gửi trùng |
| **Hai báo cáo khác scope** | Khác UoM, batch, SLoc, HU, stock category, timestamp hoặc cache | Cố định cùng khóa và làm mới báo cáo |
| **Giao dịch độc lập/cộng trùng tồn** | Dest tăng có document riêng; source giữ; tổng tăng | Truy original posting, reversal và đối tượng tạo trước khi correction |
| **Sai dữ liệu chủ/luồng cấu hình** | Storage type, bin, HU mapping hoặc stock determination không đúng | Phân tích customizing/mapping; thử với ca test có kiểm soát |
| **Lệch sổ và thực tế tồn** | Có bằng chứng đếm vật lý khác book stock sau truy mọi document | Điều chỉnh theo quy trình kiểm kê được duyệt, giữ audit trail |

Không dùng **inventory adjustment** như một cách mặc định để xử lý missing confirmation. Nếu hệ thống vẫn có WT/TO mở, adjustment độc lập có thể làm thất lạc lịch sử hoặc tạo chênh lệch mới khi task cuối cùng được confirm.

## 7. Cây quyết định: từ dấu hiệu đến thao tác đúng

~~~mermaid
flowchart TD
    A[Thấy bin đích thay, tồn nguồn không giảm] --> B{Đích tăng confirmed stock?}
    B -->|Chưa| C{WT/TO còn open?}
    C -->|Có| D[Kiểm tra vật lý và bước xác nhận còn thiếu]
    D --> E{Hàng đã chuyển vật lý?}
    E -->|Có| F[Xác nhận task gốc khi hợp lệ và được phép]
    E -->|Chưa| G[Hoàn tất di chuyển hoặc hủy/sửa task đúng quy trình]
    C -->|Không| H[Kiểm tra cùng stock identity, báo cáo stale, status history]
    B -->|Đã tăng| I[Khóa cùng cut-off, tính tổng nguồn + đích + transit]
    I --> J{Tổng có bảo toàn?}
    J -->|Có| K[Truy chặng trung gian, stock category hoặc movement khác]
    J -->|Không| L[Truy mọi chứng từ nguồn/đích và queue]
    L --> M[Xác minh hàng thực, xác định posting sai hoặc đọc lệch]
    F --> N[Đọc lại status và stock source/target]
    G --> N
    H --> N
    K --> N
    M --> N
    N --> O[Đối soát kho, ERP nếu liên quan; đóng sự cố]
~~~

Sơ đồ mang tính **điều tra nghiệp vụ**: một mũi tên đến “đóng sự cố” chỉ được thực hiện khi chứng cứ và kiểm tra sau xử lý đã đạt. Nếu kết quả vẫn lệch, mở lại nhánh truy nguyên với dữ liệu mới.

## 8. Khắc phục theo từng nhánh, không tạo chứng từ bù sai

### 8.1. Nhánh A — Thiếu xác nhận, nguồn chưa giảm và đích mới chỉ là địa chỉ trên task

Ở ví dụ 30 EA, hệ thống vẫn A-01=120, B-05=15; task chưa confirmed.

**Nếu thực tế 30 EA đã ở B-05:**

1. Kiểm tra warehouse task gốc còn hợp lệ, số lượng, batch/HU, quy tắc scan, quyền xác nhận và việc chưa có confirmation thành công.
2. Hoàn tất đúng confirmation hoặc quy trình phục hồi trạng thái tác vụ theo giải pháp đã triển khai; giữ liên kết task và người thực hiện. Nếu đã có server commit nhưng RF trả timeout, **không gửi confirm lần hai** khi chưa kiểm tra.
3. Đọc lại status và stock: mục tiêu **A-01=90, B-05=45, total=135** cho chuyển đơn bước đã hoàn tất.
4. Nếu vẫn không đạt, truy message/error log và chuyển cho chủ hệ thống kho; không tự tăng B-05 qua kiểm kê.

**Nếu thực tế 30 EA còn ở A-01:** yêu cầu di chuyển rồi xác nhận đúng quy trình, hoặc hủy/đổi task theo quyết định được duyệt. Không xác nhận task chỉ để đổi màu trạng thái.

**Nếu 30 EA đang ở chỗ trung gian:** xác định chặng và WT/TO tương ứng; không mặc định xác nhận cuối sẽ tự hoàn tất bước nguồn nếu bước nguồn chưa ghi nhận.

### 8.2. Nhánh B — Đích thực tăng 30 EA nhưng nguồn không giảm

Ở cùng scope, số hiện tại A-01=120, B-05=45, total=165 khác baseline 135. Điều này đòi đối soát sâu:

1. Xác minh snapshot nguồn và đích **cùng thời điểm, UoM, batch, HU và stock type**; kiểm tra có +30 từ nhập kho/điều chỉnh hợp lệ trong khoảng không.
2. Tìm material/warehouse document làm tăng B-05; lần theo reference đến task/TO và xác nhận tương ứng.
3. Tìm sự kiện đáng lẽ làm giảm A-01, lần theo message lỗi/confirmation bị thiếu; xác định hệ thống nào đang quản lý book stock gốc.
4. Kiểm đếm vật lý cả hai nơi để tránh xóa một lượng tồn **thực sự đang có**.
5. Với posting sai đã xác định, xử lý bằng **chức năng reversal/correction chính thức** có tham chiếu chứng từ và phê duyệt; nếu là lỗi giao tiếp, phục hồi đúng thông điệp và trạng thái giao dịch theo cơ chế bảo đảm không đăng trùng.
6. Kiểm tra lại tổng tại cùng phạm vi, rồi đối soát với MM-IM và FI/CO **nếu nghiệp vụ có phát sinh hạch toán**.

Một adjustment **−30 ở A-01** có thể vô tình che sai lệch nếu thật ra B-05 tăng do một receipt độc lập; sai sẽ tồn tại trong audit trail dù tổng tình cờ quay về 135. Mọi thao tác phải xuất phát từ **chứng từ gốc và hàng thực**.

### 8.3. Nhánh C — Nguồn đã giảm, hàng còn ở transit/interim

Nếu A-01=90, B-05=15, transit=30, total=135 thì cần xem bước putaway, warehouse process và các WT/TO mở. Nếu hàng thực ở B-05 nhưng task putaway chưa confirm, hoàn tất đúng bước theo quyền được giao. Nếu hàng đang vận chuyển hoặc kẹt staging, theo dõi SLA và người chịu trách nhiệm; chưa có căn cứ ghi “mất hàng”.

### 8.4. Nhánh D — EWM/WM đúng nhưng báo cáo ERP chưa đổi

Kiểm tra nghiệp vụ **có thực sự thay đổi storage location hay stock type thuộc MM** hay không. Nếu chuyển bin nội bộ một SLoc, MM-IM thường giữ nguyên tổng; **không cần chờ ERP giảm nguồn bin vì ERP có thể không có chi tiết bin đó**. Nếu là movement cần cập nhật ERP, đối chiếu warehouse request, queue và material document; phục hồi thông điệp theo quy trình tích hợp sau khi đảm bảo idempotency và không có posting đã thành công nhưng phản hồi bị mất.

## 9. Kiểm tra sau sửa và đóng sự cố

Với ví dụ đã hoàn tất 30 EA từ A-01 sang B-05, một **biên bản kiểm tra sau xử lý** có thể ghi:

| Kiểm soát | Kỳ vọng | Bằng chứng |
|---|---|---|
| WT/TO gốc | Đúng item và lượng 30 EA đã được xử lý đủ; không còn open quantity trái dự kiến | Status history, confirmed quantity, user và timestamp |
| Source bin | Tồn MAT-100/B2401 còn **90 EA** | Báo cáo warehouse stock cùng cut-off |
| Destination bin | Tồn MAT-100/B2401 thành **45 EA** | Báo cáo warehouse stock cùng cut-off |
| Interim/transit | Không còn lượng treo của giao dịch này | Task chain và interim stock |
| Tổng phạm vi | **90 + 45 + 0 = 135 EA** | Bảng reconciliation ký nhận |
| MM-IM | Nếu cùng SLoc/stock category, **tổng IM không đổi chỉ do chuyển bin** | Stock by plant/SLoc và movement reference |
| FI/CO | Không phát sinh FI posting mới chỉ vì chuyển bin nội bộ không ảnh hưởng định giá | Kiểm tra liên quan khi scope yêu cầu |
| Hàng thực | HU/batch/quantity tại đích đúng theo hệ thống | Kiểm đếm hoặc chứng cứ hiện trường phù hợp |
| Audit trail | Có log lỗi, nguyên nhân, người sửa và quyết định | Incident record và chứng từ correction |

Nếu số tồn kỳ đầu đã có nghiệp vụ khác trong thời gian điều tra, **không được áp các số 90/45 một cách máy móc**; phải tái tính từ nhật ký chứng từ thực tế.

Một biên bản sự cố đủ chất lượng nên có các trường:

~~~text
Incident ID: [mã sự cố]
System / warehouse: [EWM hoặc LE-WM; WH01]
Plant / SLoc: [P01 / 0001]
Material / batch / stock type / HU: [mã thực tế]
Original task/TO / item / quantity: [số, 30 EA]
Observed: [RF destination đã đổi; source stock chưa giảm]
Cut-off và stock snapshot: [thời điểm; source/dest/transit]
Root cause verified: [bước xác nhận thiếu hoặc lý do khác]
Physical stock verified by: [người; timestamp; kết quả]
Correction: [chứng từ, task, bước, người thao tác]
After correction: [source/dest/transit, status, total]
ERP/FI impact: [không áp dụng hoặc refs liên quan]
Approval / closure evidence: [người ký và link hồ sơ]
~~~

Những giá trị trong dấu ngoặc vuông là chỗ điền theo **chứng cứ hệ thống thực**. Không điền thông tin giả vào hồ sơ sản xuất.

## 10. Bộ tình huống kiểm thử chức năng (UAT)

Trước UAT, thống nhất hệ thống đang dùng **EWM hay LE-WM**, nghiệp vụ một/two-step, stock identity, cách xác nhận bằng RF, chính sách khi mạng gián đoạn và sự liên quan đến MM-IM. Kết quả mong đợi phải viết theo **quy trình triển khai thực tế**, không lấy một giả định kỹ thuật áp vào mọi landscape.

| ID | Đầu vào | Thao tác cần mô phỏng | Kết quả bắt buộc kiểm chứng |
|---|---|---|---|
| **UAT-01** | Bin A=120, B=15; chuyển 30 EA một bước | Tạo task, xác nhận đủ | WT/TO complete, A=90, B=45, tổng 135 |
| **UAT-02** | Như UAT-01, chưa xác nhận | Chỉ quét/chọn destination B | Trạng thái task còn open; không nhầm destination field với posted stock |
| **UAT-03** | 30 EA đã đi khỏi nguồn trong luồng hai bước | Xác nhận removal, chưa confirm putaway | Source giảm, **interim tăng** đúng lượng; tổng bảo toàn |
| **UAT-04** | RF gửi confirm nhưng mất phản hồi mạng | Gửi thao tác, giả lập timeout | Kiểm tra server status trước retry, không tạo confirm/stock posting trùng |
| **UAT-05** | Chỉ confirm được 20/30 EA nếu quy trình cho phép | Partial confirmation | Confirmed=20; open/exception=10; các stock quantities thống nhất |
| **UAT-06** | Task bị hủy sau khi hàng đã di chuyển vật lý | Cancel ở hệ thống test | Có quy trình phục hồi/correction được duyệt, không tự hạch toán tồn ảo |
| **UAT-07** | Chuyển 30 EA giữa hai SLoc cùng plant | Dùng một bước hoặc hai bước theo thiết kế | IM records, transit và destination cập nhật đúng movement reference |
| **UAT-08** | WMS đã post nhưng ERP interface đang lỗi | Tạo lỗi truyền dữ liệu test có kiểm soát | Có message log, cơ chế retry không nhân đôi, tổng stock lớp liên quan khớp sau phục hồi |
| **UAT-09** | Hai batch/HU cùng material | Chuyển một batch/HU, giữ nguyên batch/HU khác | Không cộng trộn stock identity; source/target đúng batch, UoM và HU |

Với mỗi UAT lưu **input snapshot, task ID, expected/actual status, lượng nguồn–đích–transit trước/sau, giao diện/log, material document khi có, timestamp và người kiểm thử**. Nếu UAT thất bại, phân tích nguyên nhân trước khi sửa cấu hình hoặc cho chạy lại trên cùng chứng từ test.

## 11. Bài thực hành điều tra

Tại kho **WH02**, trong cùng plant, SLoc, batch, UoM và stock category, trước chuyển có **200 EA ở bin S-10**, **25 EA ở bin D-20**, trung gian **0**. Một warehouse task yêu cầu chuyển **45 EA** từ S-10 sang D-20. Không có nhập/xuất hàng hay điều chỉnh khác trong khoảng quan sát; giả định luồng một bước.

Người vận hành nói “đã đổi destination thành D-20 trên RF”. Sau đó báo cáo source vẫn **200 EA**. Trưởng kho đang cân nhắc tạo ngay một bút toán giảm 45 EA tại nguồn.

**Câu hỏi:**

1. Tính lượng kỳ vọng tại S-10, D-20 và tổng tồn sau khi chuyển **được xác nhận hợp lệ**.
2. Nếu warehouse task vẫn **open**, quantity ở D-20 **vẫn 25 EA**, total warehouse stock là bao nhiêu? Có bằng chứng nhân đôi tồn không? Cần xác minh những gì?
3. Trong **một tình huống quan sát khác, độc lập với câu 2**, nếu D-20 báo **70 EA**, S-10 vẫn **200 EA**, transit=0 và các số cùng cut-off, chênh tổng là bao nhiêu? Có đủ căn cứ kết luận chỉ do thiếu một confirm không?
4. Nếu quy trình thực tế là **hai bước** và source còn **155 EA**, D-20 vẫn **25 EA**, interim **45 EA**, cần tìm bước nào còn chờ?
5. Nếu chỉ chuyển bin nội bộ cùng SLoc và không đổi stock category/định giá, có cần xuất hiện một material document và FI posting mới cho mỗi lần chuyển bin không?

<details>
<summary>Đáp án và cách tự đối chiếu</summary>

1. Kỳ vọng **S-10=155**, **D-20=70**, interim=0. Tổng trước và sau đều là **225 EA**.
2. **200 + 25 = 225 EA**, không có bằng chứng nhân đôi tồn theo số kho hiện tại. Destination chỉ có thể đã đổi như **thông tin dự kiến**; kiểm tra task/server confirmation, hàng vật lý, batch/HU, RF logs rồi mới quyết định xác nhận hoặc hủy/sửa task.
3. Tổng = 200 + 70 = **270 EA**, tăng **45 EA** so với baseline 225. Đây là số **bất thường** nếu mọi giả định cùng cut-off đúng. Phải kiểm tra độc lập việc dest tăng, source chưa giảm, transaction log, posting khác và lượng vật lý; thiếu một confirm **chưa đủ** chứng minh căn nguyên.
4. **155 + 25 + 45 = 225 EA**; hàng đã đi khỏi nguồn nhưng chưa vào đích trong sổ. Kiểm tra **putaway/final placement confirmation** hoặc WT/TO của bước nhận vào D-20, đồng thời xác minh hàng thực đang ở đâu.
5. **Không nhất thiết.** Chuyển bin nội bộ có thể được thực hiện tại lớp WM/EWM mà không thay đổi tổng IM/FI. Chỉ kiểm tra material/accounting document khi luồng đã triển khai có phát sinh chuyển SLoc, stock type hoặc hạch toán liên quan.

</details>

## 12. Checklist đóng điều tra “đổi vị trí nhưng nguồn chưa giảm”

- [ ] Xác định **destination field, RF scan hay posted stock tại đích** đã đổi.
- [ ] Phân biệt source **bin** với source **storage location** và số liệu ERP.
- [ ] Chốt **material, batch, HU, stock type, plant, warehouse, SLoc, UoM và cut-off**.
- [ ] Tìm đúng **WT/TO, confirmed quantity, open quantity, từng bước và status history**.
- [ ] Phân loại **một bước, hai bước, interim/transit** và chặng còn thiếu confirmation.
- [ ] Kiểm tra **RF/server acknowledgement, queue, material documents, reversal** khi liên quan.
- [ ] Xác minh hàng **thực đang ở nguồn, đích hay transit**, không xác nhận khống.
- [ ] Đối soát phương trình **nguồn + đích + trung gian**, bổ sung các movements độc lập.
- [ ] Khắc phục bằng **chức năng chuẩn gắn chứng từ gốc** và quyền được giao; không tạo adjustment để che số liệu.
- [ ] Đọc lại trạng thái, lượng tồn và liên phân hệ **WM/EWM–MM-IM–FI/CO nếu có tác động**, ghi người chịu trách nhiệm và bằng chứng đóng sự cố.

Điểm mấu chốt của bài điều tra là **truy được xác nhận thiếu ở đúng chặng của quá trình chuyển**, đồng thời chỉ kết luận sai lệch tồn sau khi lượng nguồn, đích và trung gian được so sánh trên **cùng phạm vi và cùng thời điểm**. Với SAP Functional, kết quả tốt là vừa khôi phục đúng trạng thái nghiệp vụ, vừa bảo toàn số lượng và lịch sử chứng từ để các phân hệ kho, mua hàng, sản xuất, logistics và kế toán tiếp tục đối chiếu được.

# Kiểm kê một vị trí đang có tác vụ mở và xác định thời điểm được phép ghi chênh lệch

## 1. Vì sao kiểm kê vị trí có warehouse task đang mở dễ dẫn đến điều chỉnh sai?

Trong kho quản lý bằng **SAP Extended Warehouse Management (SAP EWM)**, một vị trí lưu trữ (*storage bin*) có thể đang được nhân viên lấy hàng, đặt hàng, chuyển kiện hoặc xử lý hàng trả. **Warehouse task (WT)** được tạo chưa chắc đã thực hiện; hàng có thể đã dịch chuyển ngoài thực địa nhưng thiết bị RF chưa xác nhận; hoặc nhân viên đã xác nhận một phần trong khi lượng còn lại vẫn **open**. Nếu kiểm kê ngay lúc này mà không xác định **thời điểm chốt** và **trạng thái từng tác vụ**, chênh lệch giữa đếm thực tế với book stock có thể chỉ là **chuyển động đang diễn ra**, không phải mất/thừa hàng.

Bài thuộc chương **Quản lý kho SAP EWM** trong phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ. Chủ đề trực tiếp là **kiểm kê một vị trí đang có tác vụ mở và xác định thời điểm được phép ghi chênh lệch**.

Sau bài học, người học có thể:

1. Phân biệt **số đếm thực tế**, **EWM book stock**, **stock được giữ cho WT**, **stock staging/in transit**, **stock loại kiểm nghiệm** và **tồn trong ERP Inventory Management (IM)**.
2. Xác định đúng **warehouse, storage type, bin, product, batch, handling unit (HU), stock type, owner và cut-off timestamp** khi kiểm kê.
3. Kiểm tra **WT open, WT confirmed từng phần, WT canceled/reversed, outbound delivery và queue** trước khi chốt PI difference.
4. Giải thích khi nào được **tạo phiếu/ghi kết quả đếm**, khi nào được **duyệt và post chênh lệch**, theo chức năng và khóa kiểm soát của hệ thống.
5. Tái hiện tình huống **thuong-mai / TM-08**: HH-08, kho **K01**, vị trí **A01/A02**, kiện **HU-81, HU-82, HU-RT08**, tác vụ lấy **25 chiếc** và biến thể mới lấy được **23 chiếc**.
6. Thiết kế bộ SIT/UAT có bằng chứng số lượng, trạng thái WT, thời gian, chứng từ EWM–ERP và tác động FI/MM khi thật sự phát sinh chênh lệch tồn.

> **Phạm vi ngữ cảnh:** Dữ liệu **thuong-mai / TM-08**, công ty **TM01**, kho **K01**, tháng **06/2026**, múi giờ Việt Nam; vật tư **HH-08**, đơn vị **chiếc**, lô **L8**. Trong bài tập chính, thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Chỉ lấy nhánh **kho và kiểm kê đang có WT mở**; các tình huống thanh toán, tín dụng, giao dịch nội bộ, TM và vốn lưu động là **nhánh độc lập**. Không cộng các dòng số liệu từ những nhánh đó vào tồn K01.

## 2. Phân biệt bốn trạng thái tồn trước khi đếm

### 2.1. Vật lý và sổ sách không luôn di chuyển đồng thời

| Khái niệm | Đang trả lời câu hỏi gì? | Điều không được suy ra |
|---|---|---|
| **Physical count at bin** | Người kiểm đếm thực sự nhìn thấy bao nhiêu tại A02 vào một thời điểm? | Không tự biết số đó thuộc HU, batch và stock type nào nếu không ghi |
| **EWM book stock** | Theo hệ thống EWM, bao nhiêu đang nằm ở bin/HU/product/stock segment? | Không chứng minh có thể xuất ngay nếu còn block/QM/WT reservation |
| **Allocated/reserved for WT** | Bao nhiêu đã được chỉ định cho task picking/putaway? | Chưa chắc hàng đã rời bin hoặc đã hoàn thành chuyển động |
| **Stock at staging/interim location** | Bao nhiêu đã chuyển từ bin nguồn sang nơi gom/đóng hàng? | Không mặc nhiên đã **post goods issue** ra khỏi tồn của doanh nghiệp |
| **ERP IM stock** | Số lượng/giá trị tồn tại cấp plant/storage location/stock type theo IM là bao nhiêu? | Không có luôn độ chi tiết **bin/HU/WT** như EWM |
| **Available stock** | Sau kiểm soát stock type, reservation/WT và những giới hạn khác còn khả dụng bao nhiêu? | Không đồng nghĩa với tổng vật lý hay sổ sách |

EWM quản lý chi tiết tới **warehouse/bin/HU, stock type và warehouse tasks**; ERP IM thường phản ánh ở cấp tổ chức và loại tồn khác. Một **chuyển bin/pick nội bộ** có thể dịch chuyển lượng từ A02 sang staging trong EWM **mà chưa làm giảm tổng ERP IM stock**. Việc **PGI (Post Goods Issue)** cho delivery mới là mốc xuất hàng và định khoản phù hợp theo quy trình đã cấu hình.

**Quy tắc kiểm tra:** Không lấy số hiện trên màn hình “Available to Pick” làm **book quantity của kiểm kê** nếu con số đó đã trừ lượng reserved cho task nhưng hàng vẫn nằm vật lý tại bin.

### 2.2. WT phải được đọc theo thực hiện, không chỉ theo yêu cầu

| Trạng thái nghiệp vụ | Ý nghĩa thực tế | Tác động tới kiểm kê |
|---|---|---|
| **WT created/open, chưa lấy** | Có yêu cầu di chuyển nhưng hàng có thể còn ở bin nguồn | Book source và physical source có thể vẫn bằng nhau; cần chặn việc bắt đầu WT trong lúc đếm |
| **WT đang thực hiện ngoài kho** | Hàng có thể rời vị trí dù chưa xác nhận trên RF | Chênh source/destination có thể là **in-flight movement** |
| **WT partially confirmed/short picked** | Chỉ một phần được xác nhận; phần chưa lấy có thể còn open | Phải biết **lượng xác nhận thực** và **lượng còn mở** trước khi chốt |
| **WT fully confirmed** | Tác vụ đã hoàn thành theo trạng thái hệ thống | Đối chiếu source, destination, HU và quantity; không suy PGI đã post |
| **WT canceled hoặc correction** | Thay đổi trạng thái bằng nghiệp vụ được hỗ trợ | Kiểm reference/historical tasks và net effect, không cộng cả bản cũ/bản mới |
| **Delivery goods issue posted** | Hàng đã xuất khỏi tồn theo posting được thiết kế | Cần kiểm EWM outbound status, ERP document, account posting nếu có |

Tên technical status và khả năng **partial confirmation, difference handling, WT splitting** phụ thuộc loại WT, warehouse process và cấu hình; người học cần kiểm xem hệ thống đang dùng **cách tạo follow-on WT, exception code hay short-pick processing** nào. Không tự gán một mã status chung cho mọi loại SAP EWM.

### 2.3. HU và quality status là khóa kiểm kê, không chỉ nhãn

Một bin A02 có thể đồng thời chứa **HU-82** và **HU-RT08**, đều là HH-08/lô L8 nhưng khác **nguồn gốc và trạng thái xử lý**. Một tổng đúng **20 chiếc** ở A02 có thể che tình trạng:

- HU-82 thiếu 1 chiếc và HU-RT08 thừa 1 chiếc;
- 5 chiếc hàng trả đã được đặt nhầm HU hoặc bin;
- 5 chiếc chờ kiểm bị tính thành unrestricted-use stock;
- một WT open bị xem như đã confirm, gây lệch source/destination.

Vì vậy cần giữ **warehouse number, storage type/bin, HU, product, batch, stock category, owner/entitlement và reference của WT/return/delivery**. Khi kho không sử dụng HU management hoặc có mixed stock, bộ khóa kiểm kê được điều chỉnh theo cách cấu hình; không tự ép mọi kho phải dùng HU.

## 3. Dữ kiện kho của tình huống thuong-mai / TM-08

### 3.1. Dòng chứng từ chính (không trộn các phép thử độc lập)

Ca chính dùng công ty **TM01**, kho **K01**, sản phẩm **HH-08**, lô **L8**, đơn vị **chiếc**, giá mua ban đầu **100.000 đồng/chiếc**. Tồn đầu cho ca chính **bằng 0**. Các mốc liên quan kiểm kê:

| Ngày | Chứng từ/tác vụ | Dòng vật lý và nơi lưu |
|---|---|---|
| **04/06/2026** | **GR-81** | Nhận **60 chiếc** lô L8 trong **HU-81**, vị trí **A01** |
| **07/06/2026** | **GR-82** | Nhận **40 chiếc** cùng lô L8 trong **HU-82**, vị trí **A02** |
| **10/06/2026** | **DL-81** | Xuất **50 chiếc** từ A01 |
| **11/06/2026** | **DL-82** | Xuất **25 chiếc** từ A02; thiết bị quét có **một lần gửi lại cùng tác vụ lấy 25** |
| **12/06/2026** | **RT-08** | Khách trả **5 chiếc** từ DL-82, nhập lại trong **HU-RT08** tại **A02**; gửi lại RT-08 không được nhập thêm |

Chứng từ **DL-82** từ kho thuê ngoài có thể đến ERP muộn: **xuất thực 11/06 lúc 08:30**, ERP nhận phiếu ngày **12/06 lúc 07:30**, tức trễ **23 giờ**; mốc này là **độ trễ cập nhật**, không phải ngày xuất hàng mới. Ngày **12/06 lúc 08:00** lập hóa đơn **AR-08**, sau đó **10:00** mới nhận **RT-08**. Vì vậy đối soát **trước 10:00 và sau khi RT-08 được ghi nhận hợp lệ** sẽ có hai kết quả tồn khác nhau.

### 3.2. Roll-forward cho đúng ca chính

| Vị trí/HU | GR | Outbound | Return | Tồn cuối sau RT-08 |
|---|---:|---:|---:|---:|
| **A01 / HU-81** | 60 | −50 (DL-81) | 0 | **10 chiếc** |
| **A02 / HU-82** | 40 | −25 (DL-82) | 0 | **15 chiếc** |
| **A02 / HU-RT08** | 0 | 0 | +5 (RT-08) | **5 chiếc** |
| **Tổng lô L8 tại K01** | **100** | **−75** | **+5** | **30 chiếc** |

\[
\text{Tồn sau RT-08}=60+40-50-25+5=30\text{ chiếc}.
\]

Theo bin:

\[
A01=10,\qquad A02=15+5=20,\qquad K01=10+20=30.
\]

**Thời điểm phải nêu rõ:** Ngay trước RT-08, tổng tồn là **100−75=25 chiếc** gồm **A01 10 + A02/HU-82 15**. Sau khi RT-08 được nhận/ghi đúng trạng thái, tổng mới là **30 chiếc**. Nếu kho và ERP chưa đồng bộ cùng cut-off, **không post PI difference 5 chiếc** chỉ để hai màn hình khớp ngay.

### 3.3. Một lần gửi lặp không phải một lần lấy hàng mới

Khi máy quét gửi lại cùng task lấy **25 chiếc** cho DL-82, tổng outbound của ca chính vẫn chỉ là **25 chiếc**, không phải **50**. Bằng chứng cần có: **WT ID/execution/correlation ID, log gửi gốc và retry, trạng thái server, confirmed quantity, outbound delivery quantity, EWM stock và ERP goods issue document**.

Không dựa riêng vào câu “máy quét báo timeout” để chạy pick/PGI lần hai. Nếu server đã commit, retry phải được xử lý **không tạo thêm movement** hoặc cần correction/reversal theo thủ tục. Để chứng minh inventory đúng, đối chiếu cả **A02/HU-82 từ 40 xuống 15** và **K01 tổng 30 sau RT-08**, không chỉ xem delivery status.

### 3.4. Chi phí dùng khi thật sự phát sinh chênh lệch sau định giá

Ca chính có giá mua ban đầu **100.000 đồng/chiếc**, và đến **15/06** hóa đơn cước mua **IN-08** là **1.000.000 đồng**, được phân bổ **theo số lượng cho toàn bộ 100 chiếc**, kể cả chiếc đã bán. Theo giả định học tập:

\[
\text{Giá trị đơn vị sau phân bổ cước mua}
=100.000+\frac{1.000.000}{100}
=110.000\text{ đồng/chiếc}.
\]

Tồn cuối **30 chiếc** của ca chính sau cước mua có giá trị **3.300.000 đồng**; đây là dữ kiện đối chiếu tài chính của ca. **Cước vận tải giao cho khách** là chi phí bán hàng độc lập và **không được cộng vào đơn giá nhập 110.000**.

Nếu có một **chênh lệch kiểm kê được xác minh sau ngày 15/06**, giá trị điều chỉnh phải dựa trên **valuation thực tế và account determination của hệ thống**. Mức **110.000 đồng/chiếc** có thể dùng để **tính ví dụ minh họa** với giả định mọi chiếc HH-08 ở scope này mang cùng unit valuation sau phân bổ; không mặc nhiên áp cứng 110.000 cho một hệ thống SAP có giá tiêu chuẩn, moving average, currency hoặc phương pháp định giá khác.

## 4. Kiểm kê vật lý có open WT: các bước và cổng kiểm soát

### 4.1. Phân biệt tạo phiếu, đếm, nhập đếm và post difference

| Giai đoạn | Hoạt động | Được phép khi WT còn open? |
|---|---|---|
| **Chuẩn bị kế hoạch kiểm kê** | Xác định bin, stock identity, người đếm, cutoff, danh sách WT | **Có thể**, thường chưa tác động stock |
| **Tạo physical inventory (PI) document** | Chỉ rõ vùng/đối tượng kiểm kê và trạng thái khóa theo cấu hình | **Phụ thuộc EWM**; có thể bị ngăn khi WT liên quan chưa xử lý |
| **Kiểm đếm vật lý** | Ghi lượng nhìn thấy tại thời điểm đóng băng thao tác hoặc đã kiểm soát luồng movement | **Chỉ đáng tin cậy** khi bảo đảm không có di chuyển ngoài danh sách được kiểm soát |
| **Nhập và lưu kết quả count** | Ghi count vào PI document, giữ timestamps và differences tạm tính | Tùy hệ thống, có thể ghi count nhưng **chưa được duyệt/post chênh lệch** |
| **Recount / investigation** | Xác minh discrepancy, HU, stock type, open/confirmed WTs và queue | **Cần thiết** khi có in-flight work hoặc dấu hiệu chênh |
| **Approve / post PI difference** | Điều chỉnh EWM stock; nếu liên quan, đồng bộ IM và giá trị FI | **Chỉ sau khi** đã xử lý/đối ứng task, snapshot và được người có quyền duyệt |

**Không có quy tắc phổ quát “cứ còn WT open là luôn cấm nhập count” hoặc “cứ tạo được PI document là được post difference”.** EWM có thể áp dụng **storage-bin lock, physical inventory blocking, movement restrictions hoặc process-specific validations**. Quyền và thời điểm cuối cùng phải theo **cấu hình EWM, quy trình kho đã duyệt và các ràng buộc của PI document**, không dựa vào một ví dụ chung.

### 4.2. Trình tự chuẩn khi phát hiện task đang mở

1. **Chọn phạm vi nhỏ nhất:** warehouse K01, storage type, bin **A02**, HU, HH-08, batch L8 và stock type. Chụp EWM book stock, reservation và WT list, không chỉ tổng warehouse.
2. **Ghi thời điểm chốt \(T_0\)** (ngày, giờ, timezone) cùng các movement đã post trước đó và trạng thái interface; xác định scope bin hoặc cả bin+staging cần đếm.
3. **Dừng/tạm khóa chuyển động theo quy trình** tại vùng kiểm kê: không khởi tạo pick/putaway mới, không để WT đang thực hiện tiếp tục mà người kiểm không biết. Nếu kho dùng *cycle counting* không ngừng toàn bộ, phải có phương pháp cutoff/transaction reconciliation đã được phê duyệt.
4. **Tra tất cả WTs liên quan:** open, đang pick, partially confirmed, confirmed, canceled, difference/exception; tìm task source/destination, lượng yêu cầu, lượng đã xác nhận và HU.
5. **Xác định vị trí vật lý của hàng đang di chuyển:** tại A02, trên xe nâng/kiện, ở staging hoặc đã PGI; hỏi người vận hành và đối chiếu RF/event log.
6. **Hoàn tất hoặc xử lý đúng WT** theo thực tế: confirm phần đã thực hiện, giữ phần chưa làm ở trạng thái open/điều chỉnh được chấp thuận, hoặc hủy/correction nếu task sai. Không xác nhận 25 khi mới thực sự lấy 23.
7. **Chụp snapshot ổn định và thực hiện count/recount:** book stock và physical stock phải cùng **bin, HU, stock type và timestamp**, không đếm trùng staging với source.
8. **Phân loại variance:** thao tác chưa confirm, queue trễ, sai HU, stock type, double retry, tài liệu bị hủy hay **thiếu/thừa vật lý thực**.
9. **Duyệt difference theo thẩm quyền và post** nếu chênh lệch thực vẫn tồn tại sau reconciliation; lấy EWM PI document, material/accounting references và trạng thái đồng bộ IM/FI.
10. **Readback:** EWM bin/HU, stock segment, ERP IM, inventory value, posting period, original/reversal references; chỉ đóng PI khi không còn lỗi không giải thích.

### 4.3. Cổng quyết định trước khi ghi chênh lệch

~~~mermaid
flowchart TD
    A[Chọn bin A02 và khóa cut-off T0] --> B[Kiểm WT, HU, stock type, queue]
    B --> C{Có WT/physical movement chưa đối ứng?}
    C -->|Có| D[Dừng movement, xác minh source/staging]
    D --> E[Confirm phần thực / giữ open phần chưa làm / xử lý correction]
    E --> B
    C -->|Không| F[Đếm/recount theo PI document đúng scope]
    F --> G{Book vs physical sau reconcile}
    G -->|Bằng nhau| H[Close count: không có difference để post]
    G -->|Khác| I[Điều tra HU, batch, QC, source docs]
    I --> J{Chênh lệch vật lý thật, được duyệt?}
    J -->|Không hoặc chưa rõ| K[Hold PI difference, xử lý exception]
    K --> B
    J -->|Có| L[Post EWM PI difference theo quyền]
    L --> M[Đối chiếu ERP IM + FI và audit trail]
~~~

**Ghi chênh lệch chỉ sau cổng J**, không phải khi vừa nhìn thấy lệch trên RF. Nếu EWM ngăn PI/count do WT mở, tuân thủ thông báo hệ thống và xử lý WT trước; không vòng qua bằng manual goods movement hoặc trực tiếp sửa tồn ERP.

## 5. Biến thể độc lập: picking 25 chiếc nhưng chỉ lấy được 23

### 5.1. Dựng lại trạng thái trước khi xuất DL-82

Đây là **nhánh thử độc lập** của tình huống **thuong-mai**. Phải **đặt lại dữ liệu trước mỗi lần thử**; không sử dụng đồng thời kết quả của nhánh này và kết quả ca chính đã xuất đủ 25 chiếc.

Ngay sau **GR-82** và trước khi thực hiện tác vụ của **DL-82**, bin **A02/HU-82 có 40 chiếc HH-08 lô L8**. Tác vụ dự kiến lấy **25 chiếc** từ A02. Trong nhánh này, nhân viên thực tế **chỉ lấy được 23 chiếc**; **2 chiếc còn mở**, chưa thực hiện.

| Đại lượng | Trước pick | Sau khi thực lấy và xác nhận đúng 23 chiếc |
|---|---:|---:|
| Lượng yêu cầu trên WT/delivery | **25** | **25** |
| Lượng đã lấy và xác nhận hợp lệ | 0 | **23** |
| Phần chưa lấy/không hoàn tất | 25 | **2** |
| Book stock tại **A02** | **40** | **17** |
| Hàng tại staging/pick destination nếu chuyển trong cùng kho | 0 | **23** |
| Tổng hàng trong phạm vi **A02 + staging** trước GI | **40** | **40** |

Phép tính:

\[
\text{Open WT quantity}=25-23=2\text{ chiếc},
\]

\[
\text{A02 after confirmed pick}=40-23=17\text{ chiếc}.
\]

**Lưu ý trạng thái kỹ thuật:** tùy EWM, hệ thống có thể tạo **WT còn lại 2 chiếc**, ghi **short pick/exception**, hoặc cập nhật open delivery quantity. Cột “lượng còn mở” biểu thị **nghĩa vụ nghiệp vụ cần xử lý**, không khẳng định mọi tenant giữ đúng một WT ID với status “partial”.

### 5.2. Nếu kiểm đếm lúc còn 2 chiếc chưa pick

Giả sử người kiểm đếm tại \(T_0\) xác nhận vật lý:

- **A02/HU-82 có 17 chiếc**.
- **Staging có 23 chiếc** đã được picking theo record hợp lệ.
- **2 chiếc chưa lấy** vẫn là yêu cầu mở, không phải hai chiếc mất.

Với book stock tương ứng **A02 17** và **staging 23**, thì:

~~~text
Bin A02:  physical 17 - EWM book 17 = 0 chiếc
Staging:  physical 23 - EWM book 23 = 0 chiếc
Entire controlled scope:
  physical (17 + 23) - book (17 + 23) = 0 chiếc
Outstanding WT demand: 25 - 23 = 2 chiếc
~~~

**Kết luận đúng:** chưa có bằng chứng thiếu hàng vật lý, nên **không post PI adjustment 2 chiếc**. Hai chiếc là **open picking quantity**, không phải inventory difference. Nếu hệ thống yêu cầu xử lý WT open trước khi chốt kiểm kê, giữ **PI pending/blocked** và xử lý task theo đúng quy trình; một count bằng book không tự gỡ các ràng buộc của WT.

### 5.3. Nếu hàng đã rời bin nhưng chưa xác nhận trên RF

Xét **giả định bổ sung riêng**, không phải trạng thái đã xảy ra trong ca: nhân viên đã **chuyển vật lý 23 chiếc** từ A02 ra staging nhưng hệ thống **chưa ghi nhận WT confirmation nào**. Tại một mốc lúc này, EWM có thể vẫn xem **A02 40**, staging **0** trong khi thực tế:

| Khu vực | EWM book trước xác nhận | Physical count | Chênh vật lý − book |
|---|---:|---:|---:|
| A02 | **40** | **17** | **−23** |
| Staging | **0** | **23** | **+23** |
| **Tổng khu vực** | **40** | **40** | **0** |

Không được post **thiếu 23 tại A02 và thừa 23 ở staging** như hai PI differences thực, vì chúng thể hiện **một chuyển động chưa xác nhận**. Phải xác minh goods location, tránh double confirm, hoàn tất WT confirmation cho **23 chiếc thực** và để **2 chiếc còn mở** theo thiết kế. Sau khi EWM book và physical thống nhất, mới xem còn variance độc lập nào không.

### 5.4. Tín hiệu lỗi: RF báo đã pick 25 nhưng vật lý mới có 23

Nếu vì gửi trùng, mapping sai hoặc xác nhận sai, hệ thống ghi **confirmed 25** trong khi nhân viên mới thực hiện **23**, chênh lệch có thể xuất hiện theo hai chiều:

| Khu vực | Book sau confirmation sai 25 | Physical thực sau pick 23 | Delta physical − book |
|---|---:|---:|---:|
| A02 | **15** | **17** | **+2** |
| Staging | **25** | **23** | **−2** |
| Tổng | **40** | **40** | **0** |

Đây là **mismatch movement status**, không phải chứng cứ xác nhận có **thừa 2 ở A02 và thiếu 2 ở staging**. Cần truy WT confirmation/correction và DL-82 reference, hủy hoặc điều chỉnh **đúng posting sai** theo tính năng được cấp. **Không ghi hai PI differences để hợp thức hóa một confirmation sai**. Nếu shipment/PGI đã post sau đó, phải mở rộng điều tra sang outbound delivery, EWM–ERP interface và chứng từ hàng hóa.

## 6. Biến thể độc lập: đã pick 25 nhưng khách giảm còn 20 trước PGI

Đây là **một lần reset dữ liệu mới**, không tiếp nối ca pick được 23. Khởi điểm **A02/HU-82 = 40 chiếc**. Tác vụ lấy đủ **25 chiếc** được xác nhận; trước khi goods issue, khách đổi yêu cầu từ 25 còn **20 chiếc**. Theo ca **thuong-mai**, kho **trả lại 5 chiếc về A02**.

| Mốc | A02/HU-82 | Staging | Tổng stock trong khu vực trước PGI |
|---|---:|---:|---:|
| Trước pick | **40** | 0 | **40** |
| Xác nhận pick 25 | **15** | **25** | **40** |
| Hoàn tất bước trả 5 về A02 | **20** | **20** | **40** |
| Sau PGI 20 theo giả định tiếp tục luồng | **20** | **0** trong scope on-hand | **20** |

**Mốc PGI cuối cùng chỉ là diễn giải bước tiếp theo nếu người dùng thực sự post GI 20**; dữ kiện ca nêu rõ việc **trả 5 về A02 trước xuất**. Trước PGI, hàng tại staging vẫn thuộc phạm vi tồn quản lý và không được coi là đã giao cho khách.

Để chứng minh không có chênh lệch kiểm kê:

1. Ghi task gốc **pick 25** và confirmation được hệ thống lưu **một lần**.
2. Ghi **change/correction** cho outbound requirement 20; không sửa âm thầm quantity trong ảnh rồi bỏ lịch sử task.
3. Có **return/reversal movement 5 từ staging về A02** đúng HU, material/batch và owner.
4. Kiểm physical **A02 20 và staging 20** trùng EWM book sau return.
5. Nếu PGI 20 đã post, so ERP IM quantity/giá trị và delivery goods issue; **không tính 5 trả staging như customer return RT-08**, vì RT-08 là một nghiệp vụ khách trả **sau** giao hàng của ca chính.

**Điểm quyết định:** không được ghi PI difference −5 chỉ vì staging giảm từ 25 xuống 20, hoặc +5 ở A02. Đó là **chuyển lại vị trí có chứng từ**, không phải thiếu/thừa vật lý.

## 7. Biến thể độc lập: chia HU-82 thành 35 đạt và 5 chờ kiểm

Một phép thử riêng trong **thuong-mai** yêu cầu **đặt lại** trạng thái khi HU-82 đang có **40 chiếc** tại A02, rồi phân loại **35 chiếc đạt** và **5 chiếc chờ kiểm**. Tổng vật lý vẫn là **40 chiếc**, không phát sinh nhập hoặc xuất kho.

| Nhóm ở A02 | Trước tách | Sau tách/ghi nhận trạng thái |
|---|---:|---:|
| Stock đạt/khả dụng theo giả định | **40** | **35** |
| Stock chờ kiểm | **0** | **5** |
| **Tổng vật lý** | **40** | **40** |

Sự thay đổi từ **40 khả dụng** xuống **35 khả dụng** không phải **PI shortage 5**. Người kiểm cần ghi **HU split/stock status change, QM/inspection reference, số lượng và thời gian**, và đối chiếu 35+5=40 cùng book stock theo **stock type**, không chỉ tổng.

Nếu ở **một bài thử phụ khác** được phê duyệt, chỉ pick **25 chiếc từ phần đạt 35 chiếc**, sau xác nhận pick nội bộ:

- A02 còn **10 chiếc đạt + 5 chiếc chờ kiểm = 15 chiếc**.
- Staging có **25 chiếc đạt**.
- Tổng vật lý/stock của scope A02+staging vẫn **40 chiếc** trước GI.

**Không tính 5 chiếc chờ kiểm thành hàng sẵn sàng để pick** trừ khi policy đã cho phép; việc có cùng material/lô không xóa yêu cầu quality stock type. Nếu HU split còn chưa post/cập nhật hệ thống, phải xử lý tài liệu đó trước khi đánh giá PI difference. Không ghép kết quả test này với tồn cuối **A02=20** của ca chính sau RT-08.

## 8. Kịch bản kiểm kê thật sự thiếu 1 chiếc sau khi các WT đã được đối soát

**Không có chênh lệch kiểm kê thực tế nào được xác nhận trong dữ liệu gốc TM-08.** Để minh họa điều kiện **được post PI difference**, xét **giả định kiểm thử riêng**, diễn ra **sau 15/06/2026**, khi đã ghi cước mua IN-08 và toàn bộ tác vụ DL-81, DL-82, RT-08 cùng các queues liên quan **đã hoàn tất và được đối soát**. Không áp số này vào ca chính nếu chưa có kiểm đếm thật.

### 8.1. Kết quả theo dõi riêng tại mốc kiểm đếm được đóng băng

Giả sử book stock vẫn theo ca chính sau return:

| Bin/HU | EWM book tại \(T_v\) | Count vật lý giả định | Delta vật lý − book |
|---|---:|---:|---:|
| **A01 / HU-81** | **10** | **10** | 0 |
| **A02 / HU-82** | **15** | **14** | **−1** |
| **A02 / HU-RT08** | **5** | **5** | 0 |
| **Tổng K01 / HH-08 / L8** | **30** | **29** | **−1** |

Tại đây chỉ giả định **1 chiếc thật sự không còn** trong HU-82, **không** có outstanding WT, HU movement hoặc return chưa confirm và **không** có document/interface trễ chưa truy. Sau một **recount độc lập**, source/destination/stock status và timestamps đều khớp, chênh **−1** vẫn tồn tại.

### 8.2. Quy tắc duyệt và post

Chỉ được **đề nghị duyệt và post** chênh lệch **−1 chiếc** khi:

1. PI document/count được tạo theo đúng **warehouse/bin/HU/product/batch/stock type**, với count timestamp và các movement restrictions được tuân thủ.
2. WT/exception liên quan A02 và staging đã được **đối ứng hoặc xử lý có kiểm soát**; không có hàng tạm nằm ngoài bin chưa phản ánh trong báo cáo.
3. **Hai lần kiểm hoặc cơ chế xác minh** theo chính sách đã được thực hiện và người duyệt đủ quyền; không dùng đơn của nhân viên pick để tự ý giảm tồn.
4. Reconciliation EWM–ERP được kiểm đúng mốc/cut-off, **đơn vị chiếc**, cùng valuation scope và company TM01.
5. Chênh lệch được phân loại là **thiếu tồn thực**, không phải delay, duplicate RF, sai HU hay pending goods issue.
6. Chức năng EWM cho phép **post difference** ở trạng thái PI hiện hành, không có lock/error/queue ngăn cản.

Sau posting, kỳ vọng EWM **A02/HU-82 = 14**, **A02/HU-RT08 = 5**, A01 =10, tổng K01 = **29 chiếc**; đối chiếu ERP IM và giá trị FI theo posting thực tế. Trong phép tính **minh họa định giá thống nhất 110.000 đồng/chiếc** sau cước mua:

~~~text
Book stock trước difference:       30 × 110.000 = 3.300.000 đồng
PI shortage thật được duyệt:        1 × 110.000 =   110.000 đồng
Expected stock sau correction:     29 × 110.000 = 3.190.000 đồng

Quantity delta: 29 - 30 = -1 chiếc
Value delta:    3.190.000 - 3.300.000 = -110.000 đồng
~~~

Đây là **mô hình định lượng của ca học**, không thay thế **posted valuation, account determination, tolerance và FI journal entry** thật. Trong SAP, EWM PI adjustment có thể cần **gửi/chờ tích hợp sang ERP IM** để cập nhật stock valuation và accounting documents. **Thông báo difference posted ở EWM không tự chứng minh FI đã cập nhật**; kiểm material document, accounting reference và queue status sau đồng bộ.

**Phân biệt hai kết luận:** ca chính **không có shortage** và còn **30 chiếc/3.300.000 đồng**; nhánh giả định shortage **−1** sau khi đã qua cổng kiểm soát mới còn **29 chiếc/3.190.000 đồng**. Không trộn hai snapshot hoặc hạch toán nhánh giả định vào hồ sơ chính.

## 9. Cắt đúng thời gian: thực hiện vật lý, RF confirmation và ERP posting

### 9.1. Những mốc thời gian cần lưu cho mỗi tác vụ

| Mốc | Nguồn phổ biến | Ý nghĩa đối với kiểm kê |
|---|---|---|
| **WT creation time** | EWM task history | Có yêu cầu di chuyển từ lúc nào; chưa khẳng định hàng di chuyển |
| **Physical action time** | Nhân viên kho, thiết bị RF/MFS hoặc WMS activity log | Hàng thật rời bin/đến staging khi nào |
| **WT confirmation time** | EWM confirmed task/correlation ID | EWM công nhận quantity di chuyển khi nào |
| **Outbound PGI time** | Delivery/goods issue posting | Mốc xuất hàng khỏi tồn theo quy trình |
| **ERP arrival/integration time** | Queue/interface receipt | ERP nhận sự kiện từ EWM/kho thuê ngoài khi nào; có thể trễ |
| **Physical count cutoff \(T_0\)** | PI plan/count report | Đếm vật lý áp dụng cho trạng thái hàng ở mốc nào |
| **Difference posting time** | EWM PI/posting log, ERP material/FI docs | Khi nào điều chỉnh tồn/giá trị thật sự được ghi |

**Điều cốt lõi:** Nếu WT được tạo lúc \(t_1\), người kho di chuyển lúc \(t_2\), xác nhận lúc \(t_3\) và ERP nhận lúc \(t_4\), thì **bốn mốc không thể dùng thay nhau**. Để so EWM book với physical tại \(T_0\), phải biết movement **thực tế đã xảy ra hay chưa** và liệu chứng từ đã phản ánh trước hay sau \(T_0\).

### 9.2. Áp vào DL-82, AR-08 và RT-08

Trong ca:

- **DL-82 xuất thực 11/06/2026 lúc 08:30**, ERP nhận phiếu **12/06/2026 lúc 07:30**, trễ **23 giờ**.
- **AR-08 được lập 12/06 lúc 08:00**; lúc **10:00** mới nhận **RT-08 5 chiếc**.
- Hệ thống phải nhận diện cùng **DL-82** khi thông tin đến muộn; không được tạo **một lượt pick25 hoặc GI25 khác** chỉ vì arrival date đổi từ 11 sang 12.
- Trước khi RT-08 nhập lại, kho có **25 chiếc**; sau khi return được ghi hợp lệ, kho có **30 chiếc**, gồm A01 10 và A02 20.

Nếu báo cáo ERP được chụp **trước khi tích hợp xong DL-82**, số liệu EWM và ERP có thể tạm lệch vì **độ trễ đồng bộ**, không tự xác nhận đó là chênh kiểm kê. Cần tra **outbound document ID, job/queue, original event time, process status**, rồi chỉ so khi hai hệ thống ở **cùng cutoff hoặc đã dùng reconciliation bridge**.

### 9.3. Khi nào mới được dùng một con số để làm snapshot?

Một snapshot kiểm kê hợp lệ cần mô tả:

~~~text
Physical count scope:
  Warehouse=K01, Bin=A02, Product=HH-08, Batch=L8
  HU=HU-82 và HU-RT08 (hoặc các HU trong đúng nhánh)
  Stock type / owner / quantity unit=chiếc
  Cutoff T0=ngày giờ Việt Nam của lần kiểm đếm thật

At T0:
  WT IDs, open/confirmed/canceled quantity, staging balance
  Physical location of in-flight goods
  GR/DL/RT statuses, EWM / ERP queue watermark
  EWM book quantity và counted quantity

After correction:
  Approved difference quantity and reason code
  PI document/posted status, material document/accounting reference
  ERP IM quantity/value after synchronization
~~~

Ca thực hành **không ấn định một giờ kiểm đếm PI cụ thể** cho biến thể WT mở. Người kiểm thử phải **ghi giờ thật của test run**; không dùng giờ DL-82 giao hàng hoặc giờ ERP nhận phiếu xuất để giả làm giờ đếm.

## 10. Cấu hình EWM, phân quyền và loại chứng từ phải kiểm

### 10.1. Các vùng cấu hình có thể đổi kết quả

| Vùng kiểm tra | Quy tắc cần xác nhận | Dấu hiệu lỗi |
|---|---|---|
| **Physical inventory procedure/type** | Cycle counting, periodic inventory, ad hoc bin/HU/product count, scope và count entry | PI document có phạm vi không khớp stock identity |
| **Storage type / bin PI control** | Movement lock/freeze, open WT validation, blocking logic | Cho thay đổi bin đang đếm hoặc cấm sai thao tác |
| **WT confirmation/exception handling** | Partial pick, short pick, cancel/reverse, difference tolerance/exception codes | Pick23 bị xác nhận thành25 hoặc bỏ quên2 open |
| **HU/batch/stock category** | Mixed HU, HU split, inspection stock, batch restrictions | HU-RT08 cộng nhầm vào HU-82; 5 QC bị coi khả dụng |
| **RF/MFS integration** | Correlation ID, retry/deduplication, confirmation commit | Một task gửi lại tạo hai lần biến động |
| **EWM–IM integration** | Stock update, PGI/GR interface, queue error/retry, difference integration | EWM đã điều chỉnh nhưng ERP IM chưa nhận hoặc nhận hai lần |
| **Difference tolerance/approval** | Who may count, recount, approve, post, materiality/value thresholds | Một tester tự post chênh lớn hoặc bỏ qua approval |
| **Inventory valuation/account determination** | Valuation method, account determination, company code, posting period | Quantity đúng nhưng inventory G/L không khớp sau adjustment |
| **Audit and reporting** | PI history, reason code, original/reversal documents | Không thể giải thích vì sao mất hoặc thừa hàng |

Ở SAP EWM, khả năng đếm và post PI differences có thể được cung cấp qua **Fiori apps hoặc chức năng monitor/physical inventory của EWM**, tên và quyền tùy release/edition. Không suy luận một mã giao dịch từ hệ thống khác rồi coi đó là quy trình bắt buộc trên tenant. Chuyên viên Functional phải truy **business role, warehouse-specific settings, document categories/statuses và integration mapping** đã triển khai.

### 10.2. Phân quyền thao tác và phê duyệt

| Vai trò | Phạm vi trách nhiệm |
|---|---|
| **Warehouse operator / RF picker** | Xác nhận đúng phần đã lấy, báo short pick và location thật; không tự post chênh kiểm kê |
| **Counter** | Kiểm đếm tại T0, ghi đúng HU/bin/stock type, không sửa WT để ép số khớp |
| **Recount reviewer** | Kiểm chéo discrepancy và danh sách WT/queues; xác nhận physical facts |
| **Warehouse supervisor** | Phê duyệt xử lý task/correction, xác định stock hold và quyền duyệt difference |
| **EWM Functional** | Kiểm cấu hình PI/WT, document references, RF duplicate và trạng thái EWM |
| **MM/FI controller** | Đối chiếu ERP IM, valuation, FI material/accounting entries sau PI posting |
| **Integration owner** | Theo dõi queue, correlation ID, technical retries và deduplication |

Tách **người đếm** khỏi **người duyệt** nếu chính sách yêu cầu; người gây ra sai lệch picking không được tự xóa chứng từ hoặc tự post PI difference để che lỗi. Nếu hệ thống cho phép một người đảm nhiệm nhiều nhiệm vụ trong môi trường demo, vẫn phải ghi **segregation-of-duties exception** theo quản trị của tổ chức.

### 10.3. Các bằng chứng kiểm tra thực tế

| Yêu cầu nghiệp vụ | Bằng chứng cần đọc lại |
|---|---|
| Đúng HU và vị trí | Warehouse/bin stock details, HU content và batch L8 |
| Task còn mở bao nhiêu | WT requested/confirmed/open quantities, source/destination, history |
| Một lần retry không tạo thêm pick | External message key, RF retry log và một confirmation/WT result hợp lệ |
| Return RT-08 không nhân đôi | Inbound/return doc và HU-RT08 chỉ có một receipt 5 chiếc |
| Count đã được nhập, chưa post | EWM PI document status, count quantity/time, posting history |
| Difference được phép ghi | Recount evidence, open WT reconciliation, approver, authorized reason |
| ERP IM nhận PI difference | Material document/reference, stock at IM, interface queue, posting date |
| Giá trị FI khớp | Inventory G/L, offset account theo cấu hình, journal amount/currency |

## 11. Sai lệch nào nên dừng PI posting và điều tra trước?

### 11.1. Ma trận truy nguyên nhân

| Tình huống quan sát | Chênh lệch có thể là gì? | Cách xử lý trước khi post difference |
|---|---|---|
| A02 thiếu **2** trong lúc DL-82 còn WT open2 | Chưa hoàn tất pick, không phải shortage | Kiểm physical A02/staging và WT outstanding, không điều chỉnh tồn chỉ theo open demand |
| A02 “thiếu 23”, staging “thừa 23” | Movement vật lý chưa được RF xác nhận | Confirm đúng task thực hiện hoặc correction hợp lệ; re-snapshot |
| A02 “thừa 2”, staging “thiếu 2” | RF ghi confirmed25 trong khi physical23 | Đối chiếu/đảo confirmation sai, không post 2 chênh PI giả |
| Staging trả **5** về A02 trước PGI | Chuyển nội bộ hợp lệ | Kiểm movement 5 và requirement20, không ghi tăng tồn tổng |
| Available stock giảm **5** sau HU-82 split | 5 chuyển sang stock chờ QM | Xem stock type, không post shortage |
| A02 chỉ có 15 khi người dùng kỳ vọng 20 | Chưa tính return RT-08 hoặc đang xem cutoff trước 12/06 10:00 | So time and return status; không buộc post +5 |
| A02 tăng **10** sau gửi lại RT-08 | Return event có khả năng duplicate | Truy RT-08 ID, HU-RT08 và two material docs/queue |
| DL-82 xuất 25 trong EWM nhưng ERP còn giữ hàng | ERP chưa nhận goods issue hoặc lỗi queue | So actual GI 11/06 và ERP arrival 12/06, xử lý interface |
| Quantity A02=20 đúng nhưng HU-RT08=0 | Gán nhầm 5 hàng trả vào HU-82 hoặc batch | Truy HU/batch, receipt RT-08, kiểm stock identity |
| Có missing 1 sau khi WT/queues đã đối ứng | Khả năng thiếu vật lý thực | Recount, kiểm cutoff và phê duyệt PI adjustment theo valuation |
| PI difference đã post EWM nhưng GL chưa đổi | ERP IM/FI update chưa hoàn tất hoặc rule valuation khác | Tra queue, material docs, postings, không tự tạo thêm PI document |

### 11.2. Runbook xử lý discrepancy một cách có kiểm soát

1. **Giữ nguyên bằng chứng trước sửa:** PI document, WT IDs, user, event time, book/physical quantities, source/destination và HU references.
2. **Khoanh phạm vi:** chỉ A02/HU-82 hay cả staging, batch L8, HU-RT08, company TM01, posting period 06/2026.
3. **Phân loại tác động:** EWM task status, hàng thực di chuyển, business shipment/return, EWM–ERP sync hoặc shortage/surplus vật lý.
4. **Kiểm sự kiện lặp:** DL-82 RF retry và RT-08 return retry phải có một business effect; không resend khi chưa biết server đã commit.
5. **Sửa tại đúng lớp:** WT sai dùng chức năng cancellation/correction cho task, lỗi GR/PGI dùng business document/reversal có tham chiếu, lỗi quantity/count sửa theo PI authorization. Không “chữa” WT sai bằng inventory adjustment không có nguyên nhân.
6. **Recount và chốt snapshot mới** nếu đã có chuyển động sau T0; giữ cả lần đếm cũ và bản điều chỉnh kèm lý do.
7. **Duyệt/post chỉ khi gate đủ điều kiện**, lấy PI posting reference; sau đó đối chiếu ERP IM, stock value và FI.
8. **Kiểm hồi quy:** ca main30, partial pick23/25, return-to-bin5, QC split35/5 và interface retry, từng nhánh trên bản sao riêng.

Nếu discrepancy bị hạch toán sai và nghiệp vụ đã ảnh hưởng FI/ERP, cần phân tích **reversal hoặc correction phù hợp** thay vì xóa trực tiếp stock line trong bảng EWM/IM. Không dùng manual FI journal để làm sổ cái khớp bề ngoài trong khi EWM vẫn sai HU/bin.

## 12. Bộ kiểm thử SIT/UAT cho kiểm kê bin có warehouse task mở

Mỗi trường hợp dưới đây phải dùng **test execution ID, warehouse/bin/HU/batch/stock type, trạng thái WT, cutoff, EWM document references, ERP integration status và reviewer**. Các tình huống **short pick, giảm yêu cầu trước GI, QC split và shortage giả định** là **những phép thử độc lập cần reset dữ liệu**; không ghép kết quả của chúng vào ca kho đã chốt.

| ID | Điều kiện/hành động | Expected và tiêu chí nghiệm thu |
|---|---|---|
| **EWM-PI-01** | Kiểm stock sau GR-81/GR-82, trước outbound | A01/HU-81 **60**, A02/HU-82 **40**, tổng **100 chiếc** đúng lô L8 |
| **EWM-PI-02** | DL-81 xuất đủ 50 tại A01 | A01/HU-81 còn **10**, document flow, WT và PGI có reference |
| **EWM-PI-03** | DL-82 xuất 25 tại A02 | A02/HU-82 còn **15**, tổng outbound 75 ở ca chính |
| **EWM-PI-04** | RF gửi lại cùng pick25 cho DL-82 | Không phát sinh WT confirm/PGI/stock decrement **25 lần hai** |
| **EWM-PI-05** | ERP nhận DL-82 trễ sau xuất thực | Event xuất **11/06 08:30**, ERP nhận **12/06 07:30**, chỉ có một business movement |
| **EWM-PI-06** | Trước RT-08 ngày 12/06 | Tồn ca chính **25**; không lấy 30 của mốc sau return |
| **EWM-PI-07** | RT-08 khách trả 5 vào HU-RT08 tại A02 | A02 HU-82 **15**, HU-RT08 **5**, A01 **10**, tổng **30** |
| **EWM-PI-08** | RT-08 được gửi lại cùng mã | Không thêm một HU mới/GR+5/credit memo thứ hai; tổng vẫn **30** |
| **EWM-PI-09** | Bản sao pick25 chỉ thực lấy 23 | Xác nhận đúng **23**, phần open **2**, A02 **17**, staging **23** |
| **EWM-PI-10** | Đếm A02 khi còn open2, source/destination đã đối ứng | Physical **17** = book **17**, PI difference **0**; task open được xử lý theo policy |
| **EWM-PI-11** | Hàng vật lý 23 đã dời staging nhưng WT chưa confirm | A02 −23/staging +23 chỉ là **in-flight mismatch**; không post PI differences |
| **EWM-PI-12** | RF sai đã confirm25 trong khi thực lấy23 | A02 book15 vs physical17, staging book25 vs physical23; sửa WT, không ghi chênh +2/−2 |
| **EWM-PI-13** | Bản sao pick25 rồi khách giảm còn20 trước PGI | Return movement5 về A02, source20/staging20, total trước GI **40** |
| **EWM-PI-14** | Bản sao HU-82 split35 đạt/5 chờ QM | Physical **40**, usable **35**, quality **5**; không shortage |
| **EWM-PI-15** | Thử lấy từ phần 5 chờ QM khi policy cấm | Hệ thống chặn/giữ đúng trạng thái; không tự coi 5 là available |
| **EWM-PI-16** | Tạo PI doc khi có WT open | Phản ứng đúng cấu hình EWM: chặn hoặc cho lập trong kiểm soát, lưu message/lock |
| **EWM-PI-17** | Thử post difference khi còn movement chưa giải thích | Bị chặn bởi hệ thống hoặc bị hold theo quy trình duyệt; không ghi giảm stock |
| **EWM-PI-18** | Giả định sau 15/06 thiếu thực1 tại HU-82, WTs/queues đã chốt | Recount xác nhận −1, được duyệt; mới post difference theo đúng config |
| **EWM-PI-19** | Sau PI post shortage1 của nhánh thử | EWM **29 chiếc**, ERP IM và FI đồng bộ, giá trị **110.000 đồng** chỉ khi valuation test phù hợp |
| **EWM-PI-20** | User không có quyền PI posting cố tự duyệt | Từ chối theo authorization/approval, có log và không có adjustment posting |
| **EWM-PI-21** | EWM PI posted nhưng queue ERP lỗi | Không gửi thêm một adjustment mới; xử lý queue/document reference rồi reconcile IM/FI |
| **EWM-PI-22** | Một kết quả count được nhập hai lần cùng execution | Không nhân đôi PI difference, lưu original/recount/correction history |

### 12.1. Kết quả PASS/FAIL/BLOCKED

Một ca **PASS** khi:

1. **Book, physical và WT status** phù hợp cùng cutoff, đúng bin/HU/product/batch/stock type.
2. Có **document reference thực** cho những movement đã post và danh sách **open/pending** cho movement chưa hoàn tất.
3. **PI difference** được tính từ **physical trừ book sau reconciliation**, không tính từ open quantity hoặc stock available.
4. Bước được thực hiện bởi **role có quyền**, đúng sequence và yêu cầu approval.
5. Khi thực sự post PI adjustment, **EWM và ERP IM/FI** được truy theo cùng business event và readback đúng quantity/value.

**FAIL** nếu kết quả trái expected, kể cả warehouse report tổng đúng nhưng HU sai, hoặc có PI adjustment che lỗi RF. **BLOCKED** khi thiếu quyền/dữ liệu hoặc hệ thống đang khóa bin không thể hoàn tất test; phải ghi lý do và owner. **NOT RUN** là chưa thực hiện, không được tự đánh dấu PASS chỉ vì tính toán mẫu cân.

### 12.2. Mẫu ghi bằng chứng và test execution

~~~text
Scenario: thuong-mai / TM-08 / EWM-PI-[case ID]
Company: TM01
Warehouse: K01
Product, Batch, UoM: HH-08 / L8 / chiếc
Bin & HU: A01-HU-81 / A02-HU-82 / A02-HU-RT08
Scope: [bin, staging, stock type, owner]
Cutoff T0: [ngày giờ Việt Nam thực của test]
Warehouse Task: [WT ID, requested, confirmed, open, status]
Related business docs: [GR-81, GR-82, DL-81, DL-82, RT-08 tùy ca]
EWM book quantity at T0: [giá trị thực]
Physical count quantity at T0: [giá trị thực]
Delta = physical - book: [số tính]
Source/destination & staging reconciliation: [bằng chứng]
PI document/count/recount status: [số và trạng thái]
Approval + difference reason: [chỉ khi cần post]
EWM PI posting / ERP IM-FI references: [số thực nếu có]
Expected vs actual, reviewer, defect ID, retest: [hồ sơ]
~~~

Các chỗ trong ngoặc vuông phải điền từ **môi trường test**; dữ kiện TM-08 không cung cấp mã WT/PI/FI thực. Không tự tạo một chứng từ có số “đẹp” để che việc chưa chạy test. Không chụp thông tin nhạy cảm của NCC/khách hàng hoặc tài khoản ngân hàng trong bằng chứng warehouse.

## 13. Bài thực hành: đếm A02 khi picking chưa kết thúc

### 13.1. Dữ kiện và câu hỏi

Xét đúng **thuong-mai / TM-08**, warehouse **K01**, material **HH-08**, batch **L8**, đơn vị **chiếc**. Sau GR-81, GR-82 kho đã nhận **60 chiếc tại A01/HU-81** và **40 chiếc tại A02/HU-82**. Sau đó DL-81 xuất 50 chiếc từ A01, còn **10 chiếc**. Các phần sau là **ba lần chạy kiểm thử độc lập**, phải reset trước mỗi lần.

**Nhánh A — picking chưa đủ:** DL-82 yêu cầu lấy **25 chiếc từ A02**, nhưng nhân viên mới lấy và xác nhận **23 chiếc**; hai chiếc còn chưa lấy. Trước PGI, staging giữ lượng đã lấy. Giả định không có movement khác tại A02 hoặc staging.

**Nhánh B — trả hàng về bin trước khi xuất:** Khởi tạo lại A02/HU-82 = **40 chiếc**, xác nhận pick đủ **25 chiếc** sang staging. Trước PGI, khách giảm số cần giao xuống **20 chiếc**, nhân viên trả **5 chiếc từ staging về A02** bằng thao tác/chứng từ đúng quy trình.

**Nhánh C — sau ca chính và một thiếu hụt giả định riêng:** Khởi tạo trạng thái chính sau RT-08: A01/HU-81 **10**, A02/HU-82 **15**, A02/HU-RT08 **5**, tổng **30 chiếc**. Chờ đến sau IN-08 ngày **15/06/2026**, giả định unit valuation **110.000 đồng/chiếc**. WTs/queues liên quan được kiểm tra và không còn movement đang thực hiện. Người đếm ghi A01/HU-81 **10**, A02/HU-82 **14**, HU-RT08 **5**. Đây là **số thiếu giả định của bài tập**, không phải sự kiện xảy ra trong ca TM-08 chính.

**Yêu cầu:**

1. Ở nhánh A, tính **open picking quantity**, book/physical A02 và staging nếu WT đã xác nhận đúng **23 chiếc**. Có được post PI difference **−2 chiếc** tại A02 không?
2. Giả sử ở một tình huống khác của nhánh A, hàng **23 chiếc đã thực chuyển** nhưng RF **chưa xác nhận**, thì physical/book tại A02 và staging có thể lệch bao nhiêu? Tổng hàng có bị mất không?
3. Nếu RF sai xác nhận **25** khi vật lý chỉ có **23**, tính chênh source/destination. Vì sao không xử lý bằng **hai PI differences đối ứng**?
4. Ở nhánh B, tính tồn tại A02/staging **ngay sau pick25** và **sau khi trả5**, trước PGI. Có được tính 5 chiếc là khách hàng trả theo **RT-08** không?
5. Ở nhánh C, tính physical–book difference tại HU-82 và tổng K01. Nêu **những điều kiện** phải đạt trước khi được post PI adjustment.
6. Với định giá theo bài **110.000 đồng/chiếc**, nếu nhánh C được phê duyệt post thiếu thực 1 chiếc, giá trị giảm tồn và tổng inventory value sau adjustment là bao nhiêu?
7. Theo ca chính, mốc **trước khi RT-08 được nhận 12/06 lúc 10:00** và mốc **sau RT-08** có tổng tồn bao nhiêu? Nếu ERP nhận **DL-82** trễ 23 giờ, có được hạch toán chênh kiểm kê cho phần ERP chưa cập nhật ngay không?
8. Trong một phép thử độc lập nữa, HU-82 tách **35 đạt + 5 chờ QM**. Tổng vật lý và available là bao nhiêu? Có phải shortage5 không?

<details>
<summary>Đáp án và cách tự đối chiếu</summary>

**1. Nhánh A:** Open picking quantity = **25 − 23 = 2 chiếc**. A02 còn **40 − 23 = 17**, staging có **23**; tổng phạm vi **40**. Nếu book và vật lý đúng **17/23** thì PI difference tại A02 = **0**, không phải −2. Hai chiếc là **lượng WT/delivery còn mở**, không phải chứng cứ mất tồn.

**2. Đã chuyển vật lý23 nhưng chưa confirm:** EWM book có thể còn **A02 40, staging 0**; physical **A02 17, staging 23**. Các delta lần lượt **−23 và +23**, tổng **0**. Cần xử lý confirmation/cut-off, không post thiếu/thừa vật lý.

**3. RF confirm sai25:** EWM book **A02 15, staging25**, physical **A02 17, staging23**; delta tại A02 **+2**, staging **−2**, tổng **0**. Đây là lỗi movement/confirmation status cần correction có tham chiếu; post PI khác biệt sẽ che sự kiện gốc và phá audit trail.

**4. Nhánh B:** Sau pick25: **A02 15, staging25**, tổng 40. Sau trả5 về A02 trước GI: **A02 20, staging20**, tổng 40. Đây là **internal return-to-bin** trước khi goods issue, **không phải RT-08** — RT-08 là khách đã nhận rồi trả lại trong ca chính.

**5. Nhánh C:** Book K01 **30**, counted **10+14+5=29**, delta **−1 chiếc** tại **A02/HU-82** và **−1 chiếc** toàn K01. Trước khi post: chốt timestamp/scope, xác minh WT open/confirmed/source–staging, queue DL/RT, stock type, HU/batch, thực hiện recount, có reason và người duyệt đúng quyền, kiểm EWM PI document cho phép posting. Nếu thiếu kiện hàng đang chuyển hoặc còn interface delay, **giữ PI pending**, chưa post.

**6. Giá trị:** Giảm **1 × 110.000 = 110.000 đồng** trong **giả định unit valuation của ca**; book inventory trước **30 × 110.000 = 3.300.000**, sau **29 × 110.000 = 3.190.000 đồng**. Bút toán FI/G/L cụ thể phụ thuộc mapping và valuation được thiết kế; chỉ kết luận khi có material/accounting documents.

**7. Mốc:** Trước RT-08, còn **100−50−25=25 chiếc**. Sau RT-08 **+5** thì còn **30 chiếc**, A01 10, A02 15+5. ERP nhận DL-82 trễ **23 giờ** không tạo ra hàng mất; phải chờ/đối soát interface và dùng cùng cutoff, **không post PI difference do lệch đồng bộ**.

**8. QC split:** Tổng vật lý **35+5=40 chiếc**, stock khả dụng **35** và **5 chờ kiểm**. Không có shortage vì hàng vẫn hiện diện nhưng bị phân loại sang trạng thái kiểm nghiệm.

</details>

### 13.2. Bảng assertion để điền khi chạy SAP thực

| Assertion | Expected | Actual từ hệ thống | Evidence cần thu | Trạng thái |
|---|---|---|---|---|
| A01 sau DL-81 | **10 chiếc** | [chưa chạy] | HU-81 stock, outbound doc | [chưa đánh giá] |
| Ca chính sau RT-08 | A02/HU-82 **15**, HU-RT08 **5** | [chưa chạy] | Bin stock + return doc | [chưa đánh giá] |
| Picking nhánh A | Confirmed **23**, open **2** | [chưa chạy] | WT status, RF messages | [chưa đánh giá] |
| Count A02 nhánh A | Physical **17** = book **17** | [chưa chạy] | Count record, bin/HU | [chưa đánh giá] |
| Nhánh B sau return-to-bin | A02 **20**, staging **20** | [chưa chạy] | WT return/correction | [chưa đánh giá] |
| Nhánh C post gate | WT/queue resolved, recount, approval | [chưa chạy] | PI log, role, reconciliation | [chưa đánh giá] |
| Nhánh C thật sự post thiếu1 | EWM/IM **29 chiếc**; valuation theo rule | [chưa chạy] | PI, material/FI documents | [chưa đánh giá] |
| Lần RF/RT gửi lại | Chỉ **một** tác động nghiệp vụ | [chưa chạy] | Event IDs, server confirmation | [chưa đánh giá] |

Không đánh dấu PASS từ bảng expected nếu chưa có actual và reference. Mã tài liệu trong tình huống chỉ là định danh nghiệp vụ; **số WT, physical inventory document, material document và accounting document thực** phải lấy từ SAP test.

## 14. Checklist trước khi cho phép ghi PI difference

- [ ] Xác nhận đúng **TM01/K01, HH-08, lô L8, bin A01/A02, HU-81/HU-82/HU-RT08**, stock type và UoM chiếc.
- [ ] Đặt **cutoff T0 có ngày, giờ, timezone Việt Nam** và ghi phạm vi bin/staging được kiểm; không dùng ERP arrival time thay giờ kiểm đếm.
- [ ] Chụp **EWM book stock, physical count, WT requested/confirmed/open/canceled và stock reserved/allocated** tại cùng mốc.
- [ ] Phân biệt **WT open2 chiếc** của nhánh pick23/25 với **PI shortage**; không giảm tồn vì số lượng chưa pick.
- [ ] Đã truy hàng vật lý đang di chuyển **A02 ↔ staging** để không post một cặp thiếu/thừa chỉ do confirmation trễ.
- [ ] Retry pick25 của DL-82 và return RT-08 **không post hai lần**; server-side documents và correlation IDs được kiểm.
- [ ] Nhánh giảm delivery trước GI đã **trả5 từ staging về A02**, không ghi nhận như khách return sau xuất.
- [ ] Nhánh HU-82 **35 đạt+5 chờ QM** vẫn là **40 vật lý**, 5 không khả dụng không phải mất hàng.
- [ ] Ca chính sau RT-08 vẫn **A01 10 + A02 HU-82 15 + A02 HU-RT08 5 = 30 chiếc**; không cộng kết quả phép thử độc lập.
- [ ] EWM–ERP IM/PGI đã được đối chiếu trên **ngày xuất thực DL-82 11/06, arrival 12/06**, không coi delay 23 giờ là thiếu hàng.
- [ ] Đã kiểm PI document status, movement locks và **không còn open WT hoặc queue liên quan chưa được giải thích** theo chính sách.
- [ ] Đã **recount/chốt bằng chứng vật lý**, phân loại nguyên nhân, có người duyệt/reason code đúng quyền trước posting.
- [ ] Nếu chênh lệch bằng **0**, **không tạo adjustment**; nếu chênh lệch chưa rõ, **hold** để điều tra.
- [ ] Nếu chênh lệch thực được post, có **EWM PI reference, ERP material document, FI/accounting posting khi áp dụng**, cùng posting period/currency.
- [ ] Giá trị sau cước mua **110.000 đồng/chiếc** chỉ dùng khi valuation scope thực phù hợp; cước giao khách không cộng vào inventory.
- [ ] Kết quả readback EWM–IM–FI và audit trail đúng; lỗi xử lý qua **WT/PI/document correction được hỗ trợ**, không chỉnh bảng dữ liệu trực tiếp.

**Kết luận:** Kiểm kê một bin có warehouse task đang mở là bài toán **đồng nhất thời điểm và luồng hàng**, không chỉ đếm bằng mắt. Tại **K01/A02**, lấy mới **23 trên yêu cầu 25** nghĩa là **2 chiếc còn mở**, không phải 2 chiếc mất. Chỉ sau khi xác định vị trí thực, giải trình WT và staging, xử lý retry/queue, đối chiếu HU–stock type, recount và được người có quyền duyệt mới có căn cứ **post chênh lệch vật lý thật**. Đó là điều kiện để EWM, ERP IM và các bút toán FI cùng mô tả **một sự kiện tồn kho**, thay vì tự tạo sai lệch do thao tác chưa hoàn tất.

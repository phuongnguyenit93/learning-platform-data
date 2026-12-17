# Thiết kế luồng phê duyệt theo giá trị, đơn vị và loại giao dịch

## 1. Vì sao luồng phê duyệt phải được thiết kế theo nhiều chiều?

Trong chương **Thiết kế quy trình đích**, một luồng phê duyệt tốt phải trả lời được ba câu hỏi: **giao dịch nào cần được duyệt, người nào có thẩm quyền và khi nào ERP mới được phép thực hiện bước tiếp theo?** Chỉ đặt một nút “Approve” hoặc gửi email cho cấp quản lý chưa đủ để kiểm soát mua sắm, bán hàng, kế toán, kho và dữ liệu quan trọng.

Trong dịch vụ **ERP_IMPLEMENTATION**, quá trình từ lựa chọn giải pháp, khảo sát chênh lệch (fit-gap), thiết kế, cấu hình đến tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ vận hành đều chịu tác động của quy tắc phê duyệt. Khi thiết kế không rõ, dự án thường gặp các vấn đề: đơn hàng được phát hành vượt thẩm quyền, hóa đơn được ghi nhận trước khi giải quyết sai lệch, một người vừa tạo vừa phê duyệt, hoặc giao dịch của hai pháp nhân bị đẩy nhầm tới cùng một người ký.

Ba chiều chính của bài là:

| Chiều quyết định | Câu hỏi | Ví dụ |
|---|---|---|
| **Giá trị** | Tổng nghĩa vụ hoặc mức ảnh hưởng của giao dịch nằm trong ngưỡng thẩm quyền nào? | Đơn mua 50 triệu đồng so với 200 triệu đồng cần cấp ký khác nhau. |
| **Đơn vị** | Giao dịch thuộc pháp nhân, chi nhánh, đơn vị kinh doanh, bộ phận hay trung tâm chi phí nào? | Mua hàng cho TM01 có hạn mức ký khác dịch vụ thuộc DV01. |
| **Loại giao dịch** | Rủi ro và nghiệp vụ của giao dịch là gì? | Đơn mua, xóa sổ tồn, đổi tài khoản ngân hàng nhà cung cấp hay bút toán điều chỉnh không dùng chung một tuyến duyệt. |

Ở đây, **“đơn vị” là đơn vị tổ chức chịu trách nhiệm và thẩm quyền**, không phải đơn vị tính hàng hóa như chiếc, thùng hoặc kg. Một giao dịch có thể mang đồng thời mã pháp nhân, phòng ban, chi nhánh, kho và trung tâm chi phí; phải quy định **trường nào quyết định tuyến duyệt**.

**Đầu ra mong đợi:** một ma trận thẩm quyền đã phê duyệt; sơ đồ trạng thái; bộ quy tắc chọn người duyệt; yêu cầu về phân tách nhiệm vụ, ủy quyền, dấu vết, tích hợp; và tập kịch bản SIT/UAT chứng minh luồng chuẩn lẫn ngoại lệ.

## 2. Đầu vào bắt buộc trước khi cấu hình

Không nên lập quy tắc bằng cách hỏi đơn giản “bao nhiêu tiền thì gửi giám đốc?”. Cần khảo sát nghiệp vụ hiện tại (*AS-IS*), thiết kế đích (*TO-BE*) và chốt những vấn đề sau với chủ quy trình, tài chính, mua sắm, kho, IT và kiểm soát nội bộ:

1. **Danh mục giao dịch:** yêu cầu mua, PO, hợp đồng, yêu cầu thanh toán, hóa đơn, bút toán điều chỉnh, ghi giảm tồn, giảm giá, thay đổi tài khoản nhà cung cấp, cấp quyền nhạy cảm và các nghiệp vụ khác thuộc phạm vi.
2. **Cấu trúc tổ chức:** pháp nhân, đơn vị kinh doanh, chi nhánh, trung tâm chi phí, kho, cấp quản lý; ngày hiệu lực và người phụ trách của từng đơn vị.
3. **Ma trận thẩm quyền hiện hành:** giới hạn giá trị và đối tượng được phép ký theo quy chế, điều lệ hoặc phân quyền được duyệt; ngoại lệ nào do cấp cao hơn quyết định?
4. **Cách định giá giao dịch:** nguyên tắc dùng tiền tệ nào, trước hay sau thuế, tính cả phí và giảm giá ra sao, dùng tỷ giá thời điểm nào, kiểm soát giao dịch chia nhỏ thế nào?
5. **Kiểm tra ngoài tuyến duyệt:** ngân sách, hợp đồng, nhà cung cấp đang bị khóa, hạn mức tín dụng, tồn kho, hợp lệ dữ liệu, kiểm soát pháp lý và phân tách nhiệm vụ.
6. **Vai trò thực tế:** ai đề nghị, ai kiểm chứng dữ liệu, ai duyệt chuyên môn, ai duyệt tài chính, ai cuối cùng cho phép phát hành hoặc ghi sổ?
7. **Yêu cầu vận hành:** ủy quyền khi vắng mặt, nhắc việc, quá hạn, trả lại sửa, thu hồi, kiểm tra lại sau khi thay đổi, lưu dấu vết và quyền khẩn cấp.

**Tài liệu cần được duyệt:** danh mục giao dịch và trường định tuyến, sơ đồ tổ chức có ngày hiệu lực, ma trận thẩm quyền, các quy tắc kiểm soát bắt buộc, sơ đồ quy trình, đặc tả ngoại lệ và các kịch bản nghiệm thu. Nếu tài liệu của hai phòng ban mâu thuẫn, ghi thành vấn đề phải quyết định; không để người cấu hình ERP tự chọn quy tắc.

## 3. Thiết lập cách tính giá trị dùng để định tuyến

Thời điểm và công thức tính giá trị là nguồn sai lệch thường gặp nhất. Cùng một PO có thể có giá trị trước thuế, sau thuế, giá trị đã nhận, số đã lập hóa đơn hoặc số còn mở. **Giá trị phê duyệt** phải được định nghĩa riêng cho từng loại giao dịch và nhất quán với quy chế doanh nghiệp.

### 3.1. Quy ước minh họa cho các bài thử

Trong ví dụ của bài này, giá trị dùng định tuyến **PO** là **tổng giá trị nghĩa vụ mua đã đề nghị theo PO, sau chiết khấu, trước VAT có thể khấu trừ và bao gồm phí/phụ phí do doanh nghiệp chịu được ghi trên PO**. Mọi ngưỡng trình bày theo **triệu VND**. Đây chỉ là **quy tắc mô phỏng**; dự án thật phải xác nhận cách xử lý thuế không được khấu trừ, vận chuyển, phụ lục hợp đồng và mức phân quyền có hiệu lực.

\[
V_{\text{PO}}=\sum(\text{số lượng}\times\text{đơn giá}-\text{chiết khấu})
+\text{phí được đưa vào nghĩa vụ PO}
\]

Ví dụ: mua 100 chiếc × 1,2 triệu/chiếc, chiết khấu 5 triệu, cộng phí 5 triệu có trên PO. Khi đó:

\[
V_{\text{PO}}=100\times1,2-5+5=120\text{ triệu VND}
\]

Nếu ghi PO bằng ngoại tệ, quy tắc cần nêu rõ tỷ giá quy đổi, nguồn tỷ giá, thời điểm chốt và xử lý thay đổi tỷ giá giữa khi trình duyệt và phát hành; **không** tự chọn tỷ giá thuận tiện để rơi xuống cấp ký thấp hơn. Với giao dịch theo tỷ lệ, chẳng hạn chiết khấu bán hàng, phải xác định mẫu số và có thể kết hợp ngưỡng phần trăm với giá trị tuyệt đối.

### 3.2. Quy tắc biên của ngưỡng

Mọi điều kiện giá trị phải có dấu bằng rõ ràng, để không tạo khoảng trống hoặc giao nhau. Ví dụ:

| Cấp | Điều kiện | Giá trị biên thử |
|---|---|---|
| Cấp A | \(0 \le V \le 50\) triệu | 50 triệu **thuộc A**. |
| Cấp B | \(50 < V \le 200\) triệu | 50,000001 triệu thuộc B; 200 triệu **thuộc B**. |
| Cấp C | \(V > 200\) triệu | 200,000001 triệu thuộc C. |

Hệ thống cần xử lý **độ chính xác tiền tệ và làm tròn** theo cấu hình đã duyệt. Ví dụ thực tế với VND có thể thử 50.000.000 và 50.000.001 đồng; không ép một khoản 50.000.001 thành 50 triệu trước khi so ngưỡng nếu quy tắc làm tròn không cho phép.

Không chỉ kiểm tra **giá trị mỗi chứng từ**. Với nhiều đơn mua liên quan cùng mục đích, nhà cung cấp, hợp đồng hoặc khoảng thời gian, nhóm kiểm soát cần quy tắc phát hiện chia nhỏ giao dịch để né ngưỡng, dựa trên tiêu chí nghiệp vụ được duyệt. **Cảnh báo giao dịch liên quan** khác với tự động cộng mọi PO của cùng nhà cung cấp: không gộp những nhu cầu độc lập thiếu căn cứ.

## 4. Xây ma trận phê duyệt theo ba chiều

Ma trận phải diễn đạt được **loại giao dịch + pháp nhân/đơn vị chịu trách nhiệm + khoảng giá trị**, kèm vai trò phê duyệt, thứ tự và kiểm soát đặc thù. Một quy tắc thiếu đơn vị sẽ dễ định tuyến sai ở tập đoàn đa pháp nhân; một quy tắc chỉ có đơn vị và giá trị sẽ không nhận ra giao dịch nhạy cảm.

### 4.1. Ma trận minh họa

Giả sử doanh nghiệp có pháp nhân thương mại **TM01** (bộ phận kho **KHO**) và pháp nhân dịch vụ **DV01** (bộ phận vận hành dịch vụ **DV**). Quy ước mọi PO phải có **kiểm tra ngân sách riêng** trước khi phát hành; việc kiểm tra này không thay thế chữ ký theo thẩm quyền.

| ID | Giao dịch / đơn vị | Giá trị hoặc điều kiện | Tuyến phê duyệt nghiệp vụ | Kiểm soát bổ sung |
|---|---|---|---|---|
| R-01 | PO hàng hóa của **TM01/KHO** | \(0 < V\le50\) triệu | Trưởng bộ phận kho hoặc người có thẩm quyền tương ứng. | Ngân sách hợp lệ; người tạo khác người duyệt. |
| R-02 | PO hàng hóa của **TM01/KHO** | \(50 < V\le200\) triệu | Giám đốc TM01. | Chủ ngân sách xác nhận trước khi phát hành. |
| R-03 | PO hàng hóa của **TM01/KHO** | \(V>200\) triệu | Giám đốc TM01 → Giám đốc tài chính tập đoàn (CFO). | Cả hai phê duyệt theo thứ tự; không được tự bỏ qua cấp. |
| R-04 | PO dịch vụ của **DV01/DV** | \(0 < V\le30\) triệu | Trưởng bộ phận dịch vụ. | Kiểm tra hạng mục dịch vụ và ngân sách. |
| R-05 | PO dịch vụ của **DV01/DV** | \(30 < V\le100\) triệu | Giám đốc DV01. | Kiểm tra hợp đồng/SOW nếu áp dụng. |
| R-06 | PO dịch vụ của **DV01/DV** | \(V>100\) triệu | Giám đốc DV01 → CFO. | Đủ hai cấp ký; không thay bằng tuyến TM01. |
| R-07 | Ghi giảm tồn kho của **TM01/KHO** | \(0 < V\le20\) triệu | Trưởng kho → Kiểm soát tài chính. | Có biên bản kiểm kê/nguyên nhân, không tự hạch toán khi chưa đủ duyệt. |
| R-08 | Ghi giảm tồn kho của **TM01/KHO** | \(V>20\) triệu | Trưởng kho → Giám đốc TM01 → CFO. | Giá trị là giá trị ghi giảm theo phương pháp được duyệt, không phải giá bán tùy ý. |
| R-09 | Đổi tài khoản thanh toán nhà cung cấp ở **mọi đơn vị** | **Không phụ thuộc giá trị PO** | Chủ dữ liệu nhà cung cấp kiểm tra → Kiểm soát tài chính xác nhận độc lập. | Kiểm tra qua kênh liên hệ đã xác minh; không để người yêu cầu tự duyệt/gỡ khóa. |

**Lưu ý:** tên vai trò, ngưỡng và tuyến trong bảng đều là **giả định dạy học**. Không suy ra đây là thẩm quyền thực tế của doanh nghiệp hay chuẩn bắt buộc của Odoo, SAP, Dynamics hoặc bất kỳ ERP nào.

### 4.2. Cùng giá trị nhưng khác đơn vị

Hai PO đều có \(V=120\) triệu VND:

- **PO-TM-120:** loại *mua hàng hóa*, pháp nhân **TM01**, bộ phận **KHO** → khớp **R-02** vì \(50 < 120 \le 200\) → **Giám đốc TM01** duyệt theo ma trận.
- **PO-DV-120:** loại *mua dịch vụ*, pháp nhân **DV01**, bộ phận **DV** → khớp **R-06** vì \(120 > 100\) → **Giám đốc DV01, sau đó CFO**.

Giá trị giống nhau nhưng tuyến khác vì **đơn vị và loại giao dịch** khác. Nếu người đề nghị đổi mã pháp nhân từ DV01 sang TM01 sau khi trình duyệt, hệ thống phải **tính lại tuyến**; không giữ trạng thái đã duyệt theo tuyến cũ.

### 4.3. Cùng đơn vị nhưng khác loại giao dịch

Với **TM01/KHO**, một PO hàng hóa 18 triệu thuộc R-01, nhưng phiếu ghi giảm tồn 18 triệu thuộc **R-07**, cần **Trưởng kho và Kiểm soát tài chính**. Thay đổi tài khoản ngân hàng của NCC-08 vẫn theo R-09 bất kể PO gần nhất là 18, 120 hay 300 triệu. Quy tắc theo *loại giao dịch nhạy cảm* không được bị một tuyến giá trị chung ghi đè.

## 5. Cách hệ thống chọn tuyến phê duyệt

Thiết kế một bộ quyết định (*approval rule engine* hoặc cấu hình workflow tương đương) cần chuẩn hóa đầu vào trước khi gán người duyệt. Tên màn hình, cấu hình và tính năng thực tế phụ thuộc nền tảng ERP, phiên bản, ứng dụng bổ sung và giải pháp đã chọn; bài này mô tả **hành vi nghiệp vụ cần đạt**, không khẳng định một nút cấu hình chung cho mọi sản phẩm.

### 5.1. Dữ liệu đầu vào để định tuyến

| Nhóm | Trường quan trọng |
|---|---|
| Định danh | Mã giao dịch, phiên bản chứng từ, loại giao dịch, nguồn tạo (ERP/API), ngày hiệu lực. |
| Tổ chức | Pháp nhân chịu nghĩa vụ, đơn vị kinh doanh/bộ phận, trung tâm chi phí, kho nếu liên quan, chủ ngân sách. |
| Giá trị | Tiền tệ, dòng hàng/dịch vụ, chiết khấu, phí, thuế theo quy tắc, giá trị quy đổi và tỷ giá chốt. |
| Quy tắc | ID/phiên bản ma trận, ngưỡng, chính sách nghiệp vụ, điều kiện rủi ro hoặc ngoại lệ. |
| Người liên quan | Người tạo, người sửa cuối, chủ ngân sách, người duyệt thực tế, người được ủy quyền, lịch hiệu lực vai trò. |
| Bằng chứng | Hợp đồng/PO, biên bản, dữ liệu định giá, căn cứ ngân sách và tài liệu hỗ trợ khác. |

**Mỗi lần gửi duyệt phải lưu bản chụp các giá trị định tuyến**. Nếu về sau phòng ban đổi tên hoặc một người chuyển đơn vị, có thể giải thích tại sao giao dịch đã chọn tuyến đó vào thời điểm được phê duyệt.

### 5.2. Thứ tự xử lý đề xuất

~~~text
Người dùng tạo và gửi chứng từ
             |
             v
Xác minh dữ liệu, đơn vị, tiền tệ,
giá trị và các điều kiện chặn
             |
             v
Áp dụng quy tắc bắt buộc:
SoD, khóa đối tác, ngân sách,
điều kiện pháp lý hoặc dữ liệu
             |
      +------+------+
      |             |
    Không đạt       Đạt
      |             |
      v             v
 Giữ / từ chối   Chọn rule theo
 + nêu lý do     loại + đơn vị
                     |
                     v
               So đúng ngưỡng
               và xác định vai
                     |
              +------+------+
              |             |
         Không tìm thấy   Hợp lệ
              |             |
              v             v
        Giữ/chuyển xử lý  Chạy các cấp
        cấu hình; không   phê duyệt
        tự động bỏ qua         |
                              v
                     Đủ duyệt và không
                       có thay đổi?
                              |
                              v
                        Cho phép bước
                       nghiệp vụ kế tiếp
~~~

Nguyên tắc thiết kế:

1. **Ưu tiên quy tắc bắt buộc** (kiểm soát pháp lý, xung đột nhiệm vụ, khóa nhà cung cấp, chứng từ không hợp lệ) trước cả tuyến giá trị. Một giao dịch bị chặn không trở nên hợp lệ chỉ vì người có chức vụ cao bấm duyệt.
2. Khi nhiều quy tắc có thể khớp, cần thứ tự rõ: **quy tắc chuyên biệt theo loại và pháp nhân/đơn vị**, sau đó mới tới quy tắc chung đã được phép sử dụng. Nếu có hai quy tắc cùng mức ưu tiên dẫn tới tuyến khác nhau, đưa về **lỗi cấu hình cần xử lý**, không chọn ngẫu nhiên.
3. **Thiếu người duyệt** hoặc vai trò hết hiệu lực → chuyển cho người quản trị thẩm quyền xử lý với dấu vết, **không** tự chuyển giao dịch tới người đề nghị hoặc bỏ qua cấp.
4. **Tuyến tuần tự** yêu cầu cấp trước hoàn tất rồi mới mở cấp sau; **tuyến song song** chỉ được coi hoàn tất khi đủ tất cả vai trò bắt buộc. Không nhầm “một người trong danh sách duyệt” với “mọi người được chỉ định đều phải duyệt”.
5. Giá trị và đơn vị định tuyến phải được **tính từ dữ liệu chuẩn của giao dịch**, không tin vào một tham số người gửi có thể tự sửa để chọn người duyệt.

## 6. Vòng đời chứng từ và điều kiện chuyển trạng thái

Một bản thiết kế TO-BE phải quy định quyền và tác dụng của từng trạng thái, kể cả đường trả lại, từ chối, thu hồi và thay đổi sau duyệt.

| Trạng thái | Ý nghĩa | Tác vụ được phép và kiểm soát |
|---|---|---|
| **Draft / Nháp** | Người lập đang nhập và sửa. | Chưa phát hành PO/chưa ghi giảm tồn; kiểm tra dữ liệu đầu vào. |
| **Submitted / Đã gửi** | Bản chứng từ được chốt cho một vòng duyệt. | Hệ thống ghi phiên bản, người gửi, ngày giờ và tính tuyến. |
| **Pending / Chờ duyệt** | Chưa đủ mọi bước phê duyệt bắt buộc. | Chỉ người được phân quyền duyệt/từ chối/trả lại; gửi nhắc việc có kiểm soát. |
| **Returned / Trả sửa** | Cần người lập bổ sung thông tin. | Các sửa quan trọng tạo phiên bản mới; vòng duyệt được tính lại. |
| **Rejected / Từ chối** | Người có thẩm quyền không chấp thuận. | Ghi lý do; không tự trở thành Approved khi gửi lại nguyên trạng. |
| **Approved / Đã duyệt** | Đủ thẩm quyền cho phiên bản được duyệt và đủ các kiểm soát chặn. | Có thể chuyển bước phát hành/ghi nhận theo điều kiện giao dịch. |
| **Reapproval required / Cần duyệt lại** | Thay đổi có thể làm mất hiệu lực quyết định trước. | Chặn hành động tiếp theo cho đến khi tuyến mới hoàn tất. |
| **Cancelled / Đã hủy** | Giao dịch bị hủy theo quy trình. | Ghi người hủy/lý do, xử lý đơn hàng hoặc cam kết đã phát sinh. |

**Approved** không luôn đồng nghĩa với **Posted/Phát hành/Đã thanh toán**. Ví dụ: PO được duyệt nhưng còn cần nhà mua hàng phát hành; hóa đơn đã được phê duyệt nghiệp vụ có thể phải qua kiểm tra kế toán trước ghi sổ; lệnh thanh toán được duyệt nhưng ngân hàng chưa thực hiện. Phải thiết kế **điểm kiểm soát cuối** trước khi giao dịch có tác động pháp lý, kế toán hoặc vận hành.

### 6.1. Điều gì làm mất hiệu lực phê duyệt trước?

Tối thiểu cần đánh giá lại khi thay đổi:

- Giá trị, đơn giá, số lượng, tiền tệ, chiết khấu hoặc phần nghĩa vụ mua.
- Pháp nhân, bộ phận chịu chi phí, trung tâm chi phí hoặc mã dự án/ngân sách.
- Loại giao dịch, nhà cung cấp, tài khoản nhận tiền, điều khoản thanh toán hoặc căn cứ hợp đồng.
- Điều khoản ảnh hưởng rủi ro, định mức, hạn mức hoặc kiểm soát đặc thù.
- Nội dung dòng hàng/dịch vụ làm thay đổi bản chất giao dịch dù tổng tiền giữ nguyên.

**Quy tắc khuyến nghị:** các trường ảnh hưởng tuyến, rủi ro hoặc căn cứ phê duyệt phải kích hoạt kiểm tra lại, thường là **gửi duyệt lại phiên bản mới**. Các thay đổi thuần hình thức có thể được miễn nếu có danh sách trường miễn duyệt được phê duyệt. Không mặc định rằng giảm giá trị thì không cần duyệt lại: đổi từ dịch vụ hợp lệ sang khoản chi bị hạn chế dù tiền giảm vẫn có thể cần tuyến khác.

### 6.2. Tách phê duyệt và thực thi

Ví dụ một PO đạt hai chữ ký nhưng tài khoản nhà cung cấp đang bị khóa xác minh. Hệ thống có thể giữ trạng thái **Approved** của quyết định mua đã hoàn tất, nhưng vẫn **không cho phát hành/đặt mua mới hoặc thanh toán** theo quy tắc khóa có hiệu lực. Cần cho người dùng thấy **nguyên nhân bị chặn** và quyền giải quyết. Không để bước “phê duyệt giá trị” vô tình tháo các chặn độc lập.

## 7. Phân tách nhiệm vụ, ủy quyền và ngoại lệ

### 7.1. Phân tách nhiệm vụ (Segregation of Duties – SoD)

Những xung đột cần kiểm tra cả ở **cấu hình vai trò** và **giao dịch thực tế**:

| Xung đột | Vì sao nguy hiểm | Kiểm soát TO-BE |
|---|---|---|
| Người lập đồng thời tự duyệt chứng từ mình lập. | Bỏ qua kiểm tra độc lập. | Chặn self-approval kể cả khi người đó mang vai trò giám đốc. |
| Người đổi tài khoản ngân hàng nhà cung cấp đồng thời xác nhận độc lập. | Có thể chuyển tiền sai hoặc gian lận. | Người xác minh qua nguồn liên hệ độc lập, ghi bằng chứng; người đề nghị không tự xác nhận. |
| Người yêu cầu ghi giảm tồn đồng thời duyệt và tự ghi sổ. | Che giấu thiếu hụt hoặc điều chỉnh không hợp lệ. | Phân vai kho/kiểm soát tài chính, quyền kế toán phù hợp và log. |
| Người lập yêu cầu chi đồng thời phát hành lệnh thanh toán cuối. | Thiếu kiểm soát trên dòng tiền. | Tách người lập, duyệt và phát hành theo phân quyền tài chính. |
| Người quản trị workflow có quyền sửa quy tắc rồi tự duyệt chứng từ. | Thay đổi ngưỡng để né kiểm soát. | Phê duyệt thay đổi cấu hình độc lập, audit và kiểm soát quyền đặc quyền. |

SoD theo giao dịch phải xét **định danh người thực hiện**, không chỉ tên chức danh. Nếu một cá nhân kiêm hai chức danh, hai bước cần hai người độc lập theo chính sách đã duyệt thì không được coi là đủ hai chữ ký.

### 7.2. Ủy quyền hợp lệ

Ủy quyền (*delegation*) phải có **người ủy quyền, người nhận, phạm vi giao dịch, giới hạn giá trị, pháp nhân/đơn vị, thời gian bắt đầu và kết thúc, người phê duyệt ủy quyền và dấu vết**. Chỉ cấp quyền trong phạm vi thẩm quyền của người ủy quyền; không cho người được ủy quyền mở rộng mức tiền hoặc tự ủy quyền vòng tiếp.

Ví dụ, Giám đốc TM01 nghỉ từ 10–14/07, ủy quyền cho Phó giám đốc duyệt **PO hàng hóa TM01 tối đa 200 triệu**. Một PO trị giá 180 triệu thuộc phạm vi ủy quyền; PO 230 triệu vẫn phải đi tuyến phù hợp có CFO và được kiểm tra mức quyền của người thay thế theo văn bản ủy quyền. Trường hợp người nhận ủy quyền đồng thời là người lập PO thì phải chuyển người có thẩm quyền độc lập hoặc chặn theo quy chế, không tự cho phép phê duyệt.

### 7.3. Quá hạn, vắng mặt và yêu cầu khẩn cấp

- **Nhắc việc:** thông báo người duyệt và thời hạn; không tự thay đổi số liệu chứng từ.
- **Nâng cấp (escalation):** sau thời hạn được duyệt, chuyển cảnh báo hoặc đề nghị người có thẩm quyền xử lý. “Escalate” không tự động đồng nghĩa với quyền ký cao hơn.
- **Người duyệt rời công ty/đổi vai trò:** xác định tuyến thay thế có hiệu lực, lưu lịch sử người cũ và thời điểm chuyển trách nhiệm.
- **Khẩn cấp:** nếu doanh nghiệp có chính sách xử lý khẩn cấp, cần quyền phê duyệt ngoại lệ được xác định trước, lý do, giới hạn, hậu kiểm và bằng chứng; không tạo con đường vượt quy tắc tùy ý hoặc hợp thức hóa sau khi giao dịch đã thực hiện trái quy định.

## 8. Mô hình kỹ thuật và dữ liệu cần thiết kế

Đội triển khai phải chuyển ma trận nghiệp vụ thành cấu hình hoặc chương trình có thể kiểm thử, truy vết và thay đổi có kiểm soát. Có thể sử dụng workflow chuẩn của ERP, bảng quy tắc cấu hình, giải pháp quản lý quy trình (BPM) hoặc cơ chế mở rộng được phê duyệt. Lựa chọn thực tế phụ thuộc khả năng sản phẩm và kiến trúc dự án.

### 8.1. Đối tượng dữ liệu tối thiểu

| Đối tượng | Nội dung cần quản lý |
|---|---|
| **Approval Policy** | Mã/phiên bản, loại giao dịch, phạm vi pháp nhân/đơn vị, ngưỡng, hiệu lực, mức ưu tiên và người phê duyệt chính sách. |
| **Approval Step** | Thứ tự/cách song song, vai trò cần ký, điều kiện hoàn thành, số người ký, thời hạn và quyền ủy quyền. |
| **Role Assignment** | Người dùng–vai trò–pháp nhân/bộ phận–ngày hiệu lực, tình trạng làm việc, người thay thế. |
| **Request Snapshot** | ID và phiên bản chứng từ, loại, đơn vị, giá trị, tiền tệ/tỷ giá, người đề nghị, chính sách áp dụng. |
| **Approval Decision** | Người ký thực, thời gian, quyết định, lý do, bước, vai trò gốc/ủy quyền và phiên bản đã xét. |
| **Exception / Escalation** | Loại ngoại lệ, lý do, người có thẩm quyền, phê duyệt, thời hạn và hành động xử lý. |
| **Audit & Integration Event** | Sự kiện gửi, duyệt, từ chối, sửa, phát hành; khóa chống lặp, tác nhân và kết quả đồng bộ. |

**Không cho cập nhật trực tiếp** các bản ghi quyết định trong quá khứ để chúng thể hiện như thể đã được phê duyệt bởi người khác. Khi sửa tuyến hoặc cấu hình, phải giữ bản cũ và thời điểm hiệu lực, phục vụ kiểm toán và đối soát.

### 8.2. Quy tắc giả lập dễ kiểm thử

Đoạn logic sau là **mã giả mô tả hành vi**, không phải API của một sản phẩm ERP:

~~~text
onSubmit(request):
    validateRequiredData(request)
    amount = calculateControlledValue(request, approvedCurrencyRule)
    snapshot = freeze(request, amount, orgUnit, transactionType)

    if violatesMandatoryControl(snapshot):
        return BLOCKED(with_reason_and_owner)

    rules = findEffectiveRules(snapshot.type, snapshot.entity,
                               snapshot.department, snapshot.date)
    route = selectSingleUnambiguousRule(rules, snapshot.amount)
    if route == NONE or route == CONFLICT:
        return BLOCKED(configuration_issue)

    approvers = resolveActiveAuthorizedPeople(route, snapshot.date)
    if not satisfiesSoD(approvers, request.creator, request.editor):
        return BLOCKED(conflict_of_interest)

    createApprovalCycle(snapshot, route.version, approvers)
    return PENDING

onMaterialChange(request):
    invalidateApprovalForPreviousVersion()
    requireNewSubmissionAndRoute()

onFinalApproval(request):
    verifySameApprovedVersionAndMandatoryControls()
    authorizeNextBusinessActionExactlyOnce(request.id, request.version)
~~~

Trong kiến trúc tích hợp, sự kiện **Approved** có thể được gửi từ hệ thống workflow về ERP. Bên nhận phải xác minh **ID giao dịch, phiên bản được duyệt, trạng thái hợp lệ, nguồn đáng tin cậy và khóa chống lặp**. Khi mạng mất kết nối, gửi lại cùng sự kiện không được phát hành hai PO hoặc ghi giảm tồn hai lần. Nếu thay đổi chứng từ trong lúc thông điệp chờ, ERP phải từ chối áp dụng phê duyệt của phiên bản cũ.

### 8.3. Bảo mật và giám sát

Quyền xem danh sách yêu cầu không tự suy ra quyền ký; quyền quản trị workflow không tự suy ra quyền xử lý giao dịch kinh doanh. Log cần cho biết **ai, khi nào, từ vai trò/đơn vị nào, đã duyệt phiên bản giá trị nào**, có ủy quyền hay không. Hệ thống phải kiểm soát truy cập log và dữ liệu nhạy cảm nhưng vẫn đảm bảo đủ thông tin cho người được phép kiểm toán. Theo dõi hàng đợi chờ duyệt, giao dịch quá hạn, xung đột SoD, lỗi đồng bộ và tình trạng không có người ký hợp lệ.

## 9. Ví dụ xuyên suốt: thiết kế ma trận cho doanh nghiệp đa đơn vị

**Bối cảnh giả định:** Doanh nghiệp Minh Phát gồm pháp nhân thương mại TM01 có bộ phận kho KHO và pháp nhân dịch vụ DV01 có bộ phận DV. Áp dụng ma trận R-01 đến R-09 ở mục 4, tiền tệ VND, ngưỡng theo triệu đồng, không có thay đổi tỷ giá trong ví dụ. Mọi giao dịch có đủ dữ liệu và ngân sách, trừ những trường hợp ghi rõ bị chặn.

### 9.1. Bộ tình huống xác định tuyến

| Mã | Giao dịch và dữ kiện | Kết quả định tuyến theo ma trận |
|---|---|---|
| T-01 | PO hàng hóa TM01/KHO, **50.000.000 VND**. | **R-01**, Trưởng bộ phận kho: 50 triệu vẫn thuộc cấp \(\le50\). |
| T-02 | PO hàng hóa TM01/KHO, **50.000.001 VND**. | **R-02**, Giám đốc TM01: đã vượt ngưỡng 50 triệu. |
| T-03 | PO hàng hóa TM01/KHO, **200.000.000 VND**. | **R-02**, Giám đốc TM01: đúng biên trên của cấp B. |
| T-04 | PO hàng hóa TM01/KHO, **200.000.001 VND**. | **R-03**, Giám đốc TM01 → CFO. |
| T-05 | PO hàng hóa TM01/KHO, **120.000.000 VND**. | **R-02**, Giám đốc TM01. |
| T-06 | PO dịch vụ DV01/DV, **120.000.000 VND**. | **R-06**, Giám đốc DV01 → CFO; cùng giá trị T-05 nhưng khác đơn vị/loại. |
| T-07 | Phiếu ghi giảm tồn TM01/KHO, **18.000.000 VND**. | **R-07**, Trưởng kho → Kiểm soát tài chính; không áp dụng tuyến PO 18 triệu. |
| T-08 | Đề nghị đổi tài khoản ngân hàng NCC-08, không có PO kèm theo. | **R-09**, Chủ dữ liệu xác minh → Kiểm soát tài chính độc lập; không xét ngưỡng PO. |
| T-09 | PO DV01/DV, **100.000.000 VND**. | **R-05**, Giám đốc DV01; bằng đúng 100 triệu. |
| T-10 | PO DV01/DV, **100.000.001 VND**. | **R-06**, Giám đốc DV01 → CFO. |

**T-05 và T-06** là cặp đối chiếu trung tâm cho việc thiết kế theo ba chiều. Nếu hai giao dịch 120 triệu bị định tuyến giống nhau chỉ vì cấu hình đánh giá theo giá trị, cần đánh dấu **FAIL** cho yêu cầu định tuyến tổ chức.

### 9.2. Nhánh thay đổi sau khi duyệt

Giả sử **T-05** trị giá 120 triệu được Giám đốc TM01 duyệt theo R-02. Trước khi phát hành, bộ phận mua sửa PO thành **210 triệu VND** nhưng giữ mã chứng từ. Hệ thống phải:

1. Lưu phiên bản cũ 120 triệu và quyết định đã duyệt của phiên bản đó.
2. Đánh dấu phiên bản mới **cần duyệt lại**; không cho phát hành theo quyết định cũ.
3. Định tuyến **R-03** cho 210 triệu: Giám đốc TM01 và CFO theo thứ tự.
4. Chỉ phát hành khi phiên bản mới đạt đủ các bước và kiểm tra ngân sách vẫn hợp lệ.

Nếu người mua chia khoản 210 triệu thành hai PO 105 triệu cùng mục đích để né CFO, quy tắc phát hiện chia nhỏ phải tạo tín hiệu cho bộ phận kiểm soát theo tiêu chí đã duyệt. Không tự gộp hai PO độc lập nếu không có bằng chứng cùng nghĩa vụ mua.

### 9.3. Nhánh thay đổi tài khoản đối tác

Người đề nghị cập nhật tài khoản ngân hàng của NCC-08, đồng thời là một người có vai trò duyệt PO dưới 50 triệu. Quyền duyệt PO của người đó **không cho phép** tự xác minh hoặc tự duyệt thay đổi tài khoản. R-09 buộc hai vai trò độc lập, bằng chứng xác nhận qua kênh liên hệ đã được kiểm chứng và thời điểm hiệu lực; trạng thái thanh toán có thể bị giữ theo quy tắc kiểm soát riêng cho tới khi xác minh xong.

### 9.4. Một ví dụ đơn vị tổ chức bị thay đổi

Một yêu cầu dịch vụ 120 triệu được tạo dưới **DV01/DV** và đang chờ CFO ở bước hai. Nếu người lập đổi pháp nhân chịu hợp đồng thành **TM01**, đây không chỉ là thay tên trường: nó có thể thay đổi người ký, ngân sách, nghĩa vụ pháp lý và báo cáo. Hệ thống phải **dừng vòng cũ, lập lại kiểm soát và tuyến theo loại giao dịch/pháp nhân mới**. Nếu ma trận chưa có quy tắc hợp lệ cho loại giao dịch mới tại TM01, phải báo **thiếu cấu hình**, không tự lấy R-02 chỉ vì cùng mức 120 triệu.

## 10. Thiết kế kiểm thử SIT/UAT cho luồng phê duyệt

**SIT (System Integration Testing)** kiểm tra ERP, hệ thống danh tính, ngân sách, mua sắm, kế toán và workflow trao đổi trạng thái đúng. **UAT (User Acceptance Testing)** chứng minh quy tắc thẩm quyền và xử lý ngoại lệ phù hợp quyết định của chủ quy trình. Nên dùng tài khoản thử theo vai trò thực, không chỉ tài khoản quản trị.

### 10.1. Bộ kịch bản cần có

| ID | Dữ liệu/thao tác | Kết quả kỳ vọng |
|---|---|---|
| AP-01 | PO TM01/KHO 50 triệu, người duyệt hợp lệ. | Chọn R-01; đúng người ký; không yêu cầu cấp B. |
| AP-02 | PO TM01/KHO 50.000.001 đồng. | Chọn R-02; không lọt vào R-01 vì làm tròn sai. |
| AP-03 | PO TM01/KHO 200.000.000 và 200.000.001 đồng, hai ca độc lập. | Lần lượt R-02 và R-03; kiểm tra cả hai biên. |
| AP-04 | Hai PO 120 triệu thuộc TM01/KHO và DV01/DV. | Tuyến khác nhau R-02 và R-06, đúng pháp nhân. |
| AP-05 | Phiếu ghi giảm tồn 18 triệu tại TM01/KHO. | Chọn R-07, đủ kho và tài chính; không dùng tuyến PO. |
| AP-06 | Đổi tài khoản nhà cung cấp do người tạo đề nghị tự duyệt. | Chặn xung đột; yêu cầu xác minh độc lập theo R-09. |
| AP-07 | Người có hai vai trò cố ký hai bước bắt buộc phải độc lập. | Không thể thay thế hai người ký độc lập khi chính sách yêu cầu. |
| AP-08 | PO 120 triệu đã duyệt, sửa lên 210 triệu rồi phát hành. | Chặn phát hành phiên bản cũ; chuyển R-03 và yêu cầu duyệt lại. |
| AP-09 | Người duyệt hết hạn ủy quyền, nghỉ việc hoặc chuyển đơn vị. | Không nhận chữ ký không hợp lệ; có đường xử lý thay thế có dấu vết. |
| AP-10 | Không tìm thấy quy tắc phù hợp hoặc có hai quy tắc trùng mức ưu tiên. | Chặn và báo lỗi cấu hình; không tự động duyệt. |
| AP-11 | Gửi hai lần sự kiện “Approved” cho cùng phiên bản. | Chỉ một lần phát hành/ghi nhận; log thể hiện sự kiện gửi lại. |
| AP-12 | ERP nhận phê duyệt của phiên bản cũ sau khi chứng từ đã sửa. | Từ chối áp dụng quyết định cũ; yêu cầu trạng thái hiện hành. |
| AP-13 | Ngân sách không đủ dù đúng tuyến và đủ chữ ký. | Hệ thống vẫn chặn theo kiểm soát ngân sách được duyệt. |
| AP-14 | Yêu cầu không duyệt trước hạn, có nhắc và escalation. | Tạo cảnh báo đúng lịch; không tự bỏ cấp hoặc trao quyền sai. |

Khi chạy, mỗi test case cần ghi: **mã giao dịch, loại, pháp nhân/đơn vị, giá trị đã chuẩn hóa, mã và phiên bản rule, người lập, người duyệt được chọn, chuỗi trạng thái, thời điểm, kết quả, ảnh/log và người chấp nhận**. Với thử nghiệm thất bại, lưu mã lỗi, cách tái hiện, mức ảnh hưởng và vòng kiểm thử lại.

### 10.2. Kịch bản liên phòng ban đến kết quả cuối

Một tuyến duyệt PO đạt trên màn hình chưa đủ để ký UAT. Cần thử:

~~~text
Yêu cầu mua → kiểm tra ngân sách → phê duyệt theo giá trị,
đơn vị, loại giao dịch → phát hành PO → nhận hàng/dịch vụ
→ đối chiếu hóa đơn → ghi nhận công nợ → thanh toán theo
quy trình độc lập → báo cáo/audit
~~~

Nếu cùng PO được duyệt hai lần sau lỗi giao diện, hệ thống phải chứng minh không tạo hai chứng từ phát hành. Nếu PO bị sửa khi đã có nhận hàng, cần áp dụng quy tắc thay đổi hợp đồng/chứng từ phù hợp và tác động tới phần đã thực hiện; không giả định luôn có thể hủy và tạo lại như chứng từ nháp.

## 11. Chuyển đổi dữ liệu, phân quyền và vận hành

### 11.1. Danh mục dữ liệu cần chuẩn bị

Để workflow chạy đúng từ ngày go-live, kế hoạch migration phải có:

- **Tổ chức:** pháp nhân, chi nhánh, phòng ban, kho, trung tâm chi phí, quan hệ báo cáo, ngày hiệu lực.
- **Người dùng và vai trò:** nhân viên còn làm việc, chức vụ, cấp ký, hạn mức, ủy quyền còn hiệu lực và trạng thái tài khoản.
- **Quy tắc:** ma trận theo loại/đơn vị/giá trị, ngày hiệu lực, phiên bản và quyền bảo trì.
- **Chứng từ đang chờ:** yêu cầu mua, PO, phê duyệt ngân sách, hóa đơn hoặc phiếu điều chỉnh chưa hoàn tất.
- **Liên kết:** ID chứng từ nguồn–đích, trạng thái phê duyệt hiện tại, người đã ký, quyết định còn hiệu lực và bằng chứng tương ứng.

Không mặc định chuyển một trạng thái “Approved” từ hệ thống cũ sang ERP mới là đủ. Phải xác minh **ai ký, phê duyệt cho giá trị và phiên bản nào, phần nghĩa vụ nào đã phát hành, thay đổi nào còn chờ**. Với chứng từ không đủ bằng chứng, cần phương án đánh giá/phê duyệt lại hoặc ngoại lệ được chấp thuận theo cơ chế dự án.

### 11.2. Cutover và giai đoạn chạy song song

Khi chuyển đổi từ hệ thống cũ sang ERP mới, cần chốt:

1. Giờ khóa việc **gửi yêu cầu mới** ở hệ thống cũ và thời điểm ERP mới bắt đầu nhận.
2. Trạng thái của các yêu cầu **đang chờ duyệt**; hệ thống nào còn thẩm quyền, có được chuyển nguyên vòng không, ai ký xác nhận danh sách.
3. Cách xử lý quyết định duyệt đến muộn từ hệ thống cũ trong lúc ERP mới đã có phiên bản chứng từ mới.
4. Kiểm tra phân quyền và ủy quyền còn hiệu lực trước ngày mở hệ thống.
5. Cách theo dõi và đối soát giao dịch đã phát hành, bị hủy hoặc sửa trong khoảng chuyển tiếp.

Nếu vận hành song song, không để hai hệ thống cùng độc lập phát hành một nghĩa vụ mua hoặc một điều chỉnh tồn. Cần có **hệ thống điều khiển chính cho từng giao dịch**, khóa đối chiếu và điều kiện dừng hệ thống cũ.

### 11.3. Hỗ trợ sau go-live

Trong hypercare, theo dõi: số yêu cầu quá hạn, quy tắc không tìm thấy người duyệt, tỷ lệ trả sửa, lỗi quyền, số giao dịch phải duyệt lại, xung đột SoD, thông điệp tích hợp trùng và số lần xử lý ngoại lệ. Đội vận hành cần nhận **ma trận đã duyệt, cách bảo trì rule, danh sách vai trò/ủy quyền, nhật ký thay đổi, quy trình xử lý không có người duyệt, runbook lỗi tích hợp và kênh quyết định**.

Mọi thay đổi hạn mức, cấp ký hoặc bộ phận sau go-live cần phê duyệt theo cơ chế quản trị thay đổi, thử hồi quy và lưu phiên bản; không sửa trực tiếp quy tắc sản xuất chỉ vì một yêu cầu đang bị kẹt.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ gắn tuyến theo số tiền, bỏ qua pháp nhân và loại giao dịch. | PO dịch vụ và ghi giảm tồn đi nhầm người ký. | Ma trận có đủ **loại + đơn vị + giá trị**, ví dụ so T-05/T-06/T-07. |
| Ngưỡng viết “50–200 triệu” thiếu dấu bằng. | 50 triệu hoặc 200 triệu có thể khớp hai rule hoặc không rule nào. | Quy định khoảng đóng/mở và thử chính xác hai bên biên. |
| Chọn giá trị đã thanh toán thay tổng nghĩa vụ PO. | Đơn lớn bị duyệt ở cấp thấp vì chưa thanh toán. | Chốt công thức giá trị kiểm soát theo từng giao dịch. |
| Mặc định người tạo cũng là người duyệt khi thiếu người có thẩm quyền. | Vô hiệu hóa phân tách nhiệm vụ. | Fail closed, báo lỗi cấu hình và dùng tuyến ngoại lệ được duyệt. |
| Duyệt xong được sửa số tiền hoặc pháp nhân mà không duyệt lại. | Phê duyệt không còn phản ánh nghĩa vụ thực tế. | Bản chụp phiên bản và tái định tuyến khi thay đổi quan trọng. |
| Coi ủy quyền là quyền ký không hạn chế. | Người nhận ký ngoài đơn vị, ngưỡng hoặc thời hạn. | Ràng buộc ủy quyền với phạm vi, hiệu lực và SoD. |
| Gửi lại thông điệp Approved tạo phát hành trùng. | Duplicated PO, chi phí và công nợ. | Khóa idempotency theo ID và phiên bản, ghi log và đối soát. |
| Chỉ kiểm thử bằng tài khoản quản trị. | Không phát hiện lỗi người dùng thật thiếu hoặc thừa quyền. | UAT theo vai trò nghiệp vụ, kiểm thử cả người tạo và người phê duyệt. |
| Tự động bỏ qua cấp khi quá hạn. | Giao dịch được phát hành không đủ thẩm quyền. | Nhắc, nâng cấp và thay thế có phê duyệt; không tự bỏ cấp. |
| Xem Approved là Paid/Posted. | Bỏ qua kiểm tra kế toán hoặc thanh toán độc lập. | Tách trạng thái phê duyệt, phát hành, ghi sổ và chi tiền. |
| Nhập nguyên trạng phê duyệt cũ vào ERP mới không có bằng chứng. | Không truy được người duyệt, giá trị và thời điểm hiệu lực. | Migration gắn chứng từ, phiên bản, người ký, quyền và hồ sơ đối soát. |

## 13. Checklist chấp nhận thiết kế TO-BE

Trước khi ký thiết kế, cấu hình hoặc nghiệm thu hệ thống, kiểm tra:

- [ ] Mọi loại giao dịch trong phạm vi có **sự kiện khởi phát, người tạo, điều kiện chặn, điểm duyệt và điểm phát hành/ghi nhận**.
- [ ] Các trường **pháp nhân, bộ phận, trung tâm chi phí, kho và chủ ngân sách** được phân biệt rõ; trường quyết định định tuyến được thống nhất.
- [ ] Giá trị phê duyệt có **công thức, loại tiền, quy tắc thuế/phí/chiết khấu, tỷ giá và thời điểm tính**, không phụ thuộc nhập tay tùy ý.
- [ ] Khoảng ngưỡng **không giao nhau và không bị bỏ trống**; có test đúng biên và vượt biên một đơn vị tiền.
- [ ] Ma trận duyệt định nghĩa **vai trò, thứ tự tuần tự/song song, số người ký, hạn và hiệu lực** cho từng loại + đơn vị + giá trị.
- [ ] SoD chặn người tạo tự duyệt và người có xung đột tự xác nhận, kể cả qua ủy quyền hoặc khi một người mang hai vai trò.
- [ ] Có phương án **thiếu người duyệt, ngoại lệ, quá hạn, trả sửa, từ chối, thu hồi và thay đổi sau duyệt**, ghi được người quyết định.
- [ ] Trạng thái **Approved** khác với **Posted/Phát hành/Thanh toán**; các kiểm soát ngân sách, khóa đối tác và pháp lý không bị duyệt giá trị làm mất hiệu lực.
- [ ] Các thay đổi lớn về số tiền, pháp nhân, loại giao dịch hoặc nhà cung cấp kích hoạt **đánh giá lại và duyệt phiên bản mới**.
- [ ] Tích hợp nhận/trả sự kiện có định danh, phiên bản, chống trùng, xử lý lỗi, xác minh nguồn và cơ chế đối soát.
- [ ] SIT/UAT bao gồm tuyến chuẩn, đúng biên, nhiều đơn vị, loại giao dịch nhạy cảm, SoD, ủy quyền, phiên bản cũ và phát hành trùng.
- [ ] Migration và cutover xử lý rõ **giao dịch đang chờ duyệt** và lịch sử ký; không tạo hai nguồn phát hành song song.
- [ ] Chủ quy trình, tài chính/kiểm soát nội bộ, IT, bộ phận bảo mật và đơn vị vận hành đã xác nhận hồ sơ thuộc trách nhiệm của mình.
- [ ] Sổ quy tắc, người sở hữu, bằng chứng kiểm thử, kế hoạch bảo trì và lịch sử thay đổi đã được bàn giao.

**Điểm cần ghi nhớ:** thiết kế luồng phê duyệt theo **giá trị, đơn vị và loại giao dịch** là chuyển quy chế thẩm quyền thành **quy tắc có thể tính, định tuyến, chặn, kiểm thử và truy vết**. Một giao dịch chỉ thực sự được kiểm soát khi đúng người duyệt **đúng phiên bản, đúng mức tiền, đúng pháp nhân và đúng bản chất nghiệp vụ**; những kiểm soát độc lập về ngân sách, dữ liệu, phân tách nhiệm vụ, hạch toán và thanh toán vẫn phải có hiệu lực cho đến khi quy trình hoàn tất.

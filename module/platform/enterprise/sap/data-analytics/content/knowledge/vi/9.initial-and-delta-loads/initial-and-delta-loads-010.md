# Khôi phục sau mất kết nối mà vẫn giữ được dấu vết nạp

> **Trọng tâm bài học:** khôi phục một luồng dữ liệu SAP bị gián đoạn mà vẫn chứng minh được lượt nào đã nhận, dòng nào đã áp dụng và phiên nào được phép công bố. **Nguyên tắc cốt lõi:** kết nối trở lại không có nghĩa dữ liệu đã đầy đủ; chỉ đóng sự cố sau khi đối chiếu đúng biên, tập khóa, giá trị có dấu và quyền, đồng thời giữ được bằng chứng trước và sau phục hồi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt lỗi truyền, lỗi quy tắc lọc, lỗi áp dụng và lỗi công bố dù chúng cùng biểu hiện thành thiếu dữ liệu.
2. Lập hồ sơ phục hồi tách vị trí nguồn, phần đã nhận, phần đã ghi bền vững và phiên báo cáo.
3. Chọn tiếp tục, đọc lại có kiểm soát hoặc tái khởi tạo theo khả năng được hỗ trợ của đúng tuyến SAP.
4. Tính và đối chiếu ca DT-06 bằng khóa chứng từ, số dòng, tổng dương/âm, công ty và người xem.
5. Thiết kế kiểm thử phát lại, gián đoạn giữa lượt và mất khả năng đọc lại mà không xóa dấu vết để làm đẹp trạng thái.

## 1. Phục hồi đường chạy khác với phục hồi sự thật của báo cáo

Một flow chuyển từ lỗi sang chạy lại có thể chỉ chứng minh kết nối đã hoạt động. Nó chưa trả lời được ba câu hỏi quan trọng hơn:

- Những thay đổi xảy ra trong lúc gián đoạn còn được nguồn hoặc tầng nhận bảo toàn không?
- Có dòng đã được đọc nhưng bị loại, đã ghi nhưng chưa xác nhận, hoặc đã nhận hai lần không?
- Báo cáo người dùng đang thấy là phiên trước lỗi, phiên đang sửa hay phiên đã nghiệm thu?

Một sai lầm phổ biến là lấy giờ tác vụ chạy lại làm mốc đọc tiếp. Nếu một chứng từ được ghi trước giờ đó nhưng chưa tới đích, cách này bỏ qua nó vĩnh viễn. Sai lầm ngược lại là đọc lại toàn bộ rồi nối thêm các dòng vào bảng hiện trạng, khiến dữ liệu được giao lại trở thành doanh thu mới.

Bài học dùng tình huống **DT-06** để cho thấy một cái bẫy khó nhận biết: tổng toàn bộ trước sửa bằng tổng nguồn, nhưng công ty A bị thừa và công ty B bị thiếu đúng số bù nhau. Sửa đúng một phần còn có thể làm tổng tạm thời xấu hơn. Đây là lý do phục hồi phải có cổng công bố, không chỉ có nút chạy lại.

### 1.1. Phạm vi và những điều bài không giả định

Bài tập trung vào bản sao dữ liệu phục vụ phân tích: trích xuất từ nguồn SAP được phép sử dụng, nhận và áp dụng tại đích như SAP Datasphere hoặc BW/4HANA, rồi cung cấp cho báo cáo hoặc SAP Analytics Cloud. Việc khôi phục kết nối không sửa, đảo hoặc hủy bút toán trên hệ thống nghiệp vụ.

Tình huống dưới đây là dữ liệu học tập tự chứa. Mã lượt, mã phiên và nhãn trạng thái do bài đặt để lập luận; chúng **không phải** tên trường kỹ thuật, record mode, offset hay workflow mặc định của SAP. Khi triển khai phải ánh xạ chúng sang bằng chứng thực của nguồn, giao diện và consumer đã chọn. Không đưa một con trỏ tự đặt vào hệ thống để giả làm checkpoint của SAP.

Mất kết nối và mất dữ liệu không đồng nghĩa. Một lỗi mạng có thể xảy ra trước khi nhận, trong khi ghi, sau khi commit hoặc chỉ lúc gửi xác nhận. Cần xác minh từng trường hợp. Bài không cam kết mọi nguồn giữ lịch sử vô hạn hoặc mọi consumer có cùng cơ chế phục hồi.

### 1.2. Bốn sản phẩm cần có khi kết thúc sự cố

| Sản phẩm | Nội dung phải nhìn thấy | Điều nó không thay thế |
|---|---|---|
| Hồ sơ sự cố | Môi trường, object, lần chạy, triệu chứng, thời điểm phát hiện và phạm vi ảnh hưởng | Không thay log hoặc trạng thái nguồn |
| Kế hoạch phục hồi | Mốc tin cậy, đoạn cần lấy lại, quy tắc sửa, cơ chế tiếp tục được phép, điều kiện dừng | Không phải quyền tự reset subscription |
| Bảng đối chiếu | Khóa, số dòng, số tiền theo dấu/công ty, trạng thái lượt và quyền người xem | Không chỉ là một ảnh chụp tổng tiền |
| Quyết định công bố | Phiên dữ liệu, phần được chấp nhận, phần còn chặn, người xác nhận và kiểm tra lịch kế tiếp | Không phải đổi nhãn job từ Failed sang Success |

## 2. Giữ riêng các mốc và bằng chứng trước khi thử lại

### 2.1. Một mốc giờ không diễn tả hết trạng thái

Tách ít nhất năm khái niệm sau trong hồ sơ:

| Khái niệm | Câu hỏi nó trả lời | Bằng chứng phù hợp theo tuyến |
|---|---|---|
| Biên dữ liệu cần đối chiếu | Người dùng muốn xem trạng thái nào? | Ngày nghiệp vụ, kỳ, phạm vi, snapshot hoặc mốc nguồn có thẩm quyền |
| Phần nguồn có thể cung cấp lại | Còn đủ thay đổi để nối từ trạng thái cũ không? | Subscription/request, vị trí nguồn, retention hoặc snapshot đã được kiểm chứng |
| Phần đã nhận | Những gì đã tới tầng thu nhận? | Request, package, run/object, log nhận và số bản tin |
| Phần đã áp dụng bền vững | Những gì đã có đúng trong sản phẩm đích? | Commit/activation/trạng thái đích phù hợp sản phẩm, tập khóa và giá trị thực đọc lại |
| Phiên đã công bố | Người dùng được phép sử dụng tập nào? | Định danh phiên công bố, manifest, mapping version, kết quả quyền và quyết định phát hành |

Không gọi tất cả là “last success”. Một request đã nhận đủ vẫn có thể bị lỗi mapping. Một bảng staging đã có dữ liệu chưa chắc đã được đưa vào model tiêu thụ. Một job kết thúc tốt không tự chứng minh phép lọc đã giữ mọi dòng hợp lệ.

Nếu hệ thống không cung cấp một mốc áp dụng bền vững như mong muốn, ghi rõ thiếu bằng chứng và dùng thủ tục kiểm chứng được thiết kế cho consumer đó. Không tự suy từ thời gian tải mới nhất sang vị trí nguồn đã xử lý đầy đủ.

### 2.2. Bộ bằng chứng tối thiểu cần chụp trước khi thay đổi

Trước hành động phục hồi có thể ảnh hưởng trạng thái, lưu các phần cần thiết trong nơi đúng quyền:

1. Hệ thống nguồn và client nếu có, edition/release, object nguồn và giao diện được hỗ trợ.
2. Consumer, connection, space hoặc đối tượng BW, flow/object và định danh các lần chạy liên quan.
3. Chế độ tải và cấu hình chạy, gồm lịch hay interval nếu sản phẩm có phân biệt.
4. Phiên bản projection/filter/mapping, khóa và quy ước biểu diễn thay đổi.
5. Trạng thái nguồn, tầng nhận, tầng áp dụng và phiên công bố; không bỏ phần chưa chắc chắn.
6. Phạm vi nghiệp vụ, số dòng theo công ty, tập khóa và số tiền nguồn/đích tại cùng biên.
7. Error message nguyên văn, correlation ID hoặc request/package ID được phép lưu; liên kết giữa các tầng.
8. Hành động đã làm, người thực hiện, lúc thực hiện, lý do, kết quả và quan sát sau đó.

Chỉ lưu dữ liệu cần xử lý. Không đưa mật khẩu, token, khóa bí mật hoặc toàn bộ nội dung rộng quyền vào tệp chia sẻ chung. Bản run details hoặc log có thể chứa cấu hình và dữ liệu nhạy cảm; kiểm tra người nhận và chính sách trước khi chia sẻ. Bài chỉ hướng dẫn lập hồ sơ, không yêu cầu gửi hồ sơ ra ngoài.

### 2.3. Phân loại tình trạng thay vì lập tức chọn nút

| Tình trạng quan sát | Chưa được kết luận | Bước kiểm chứng tiếp theo |
|---|---|---|
| Kết nối nguồn lỗi, chưa có lần đọc mới | “Mọi thay đổi đều mất” | Kiểm khả năng đọc lại và phần đã áp dụng trước lỗi |
| Tầng nhận có dòng âm, đích thiếu | “Nguồn không gửi bản đảo” | So mapping/filter và nhánh xử lý lỗi theo khóa |
| Run không có xác nhận cuối, đích đã có một phần | “Lượt đó chưa ghi gì” | Đọc trạng thái đích và cơ chế commit của consumer |
| Request mới đi qua nhưng một partition cũ còn lỗi | “Luồng hiện tại xanh nên không còn lỗ hổng” | Kiểm toàn phạm vi object/partition/request cần có |
| Tổng đích bằng nguồn | “Phục hồi xong” | So công ty, dấu, khóa, amount theo khóa và quyền |
| Không xác minh được khả năng tiếp tục từ mốc cũ | “Chạy Delta Only từ bây giờ là đủ” | Chặn công bố; đánh giá tái khởi tạo có kiểm soát |

## 3. Chọn đường phục hồi đúng với tuyến SAP

### 3.1. Cây quyết định phục hồi

Các nhánh dưới đây là quy trình xét duyệt của tình huống, không phải một thuật toán thay thế chức năng quản trị SAP.

```mermaid
flowchart TD
    A["Phát hiện gián đoạn hoặc số liệu thiếu"] --> B["Giữ log, cấu hình và phiên đang công bố"]
    B --> C["Xác minh đúng nguồn, object và consumer"]
    C --> D["Đối chiếu phần đã nhận với phần đã áp dụng"]
    D --> E{"Còn đủ chuỗi thay đổi được hỗ trợ?"}
    E -->|Có| F["Lập kế hoạch tiếp tục hoặc đọc lại có kiểm soát"]
    E -->|Chưa biết| G["HOLD và thu bằng chứng khả năng phục hồi"]
    E -->|Không| H["Đánh giá tái khởi tạo sang thế hệ mới"]
    F --> I["Sửa nguyên nhân và xử lý phần còn thiếu"]
    H --> I
    I --> J["Đọc lại khóa, dấu, công ty và trạng thái lượt"]
    J --> K{"Đủ dữ liệu, replay và quyền đạt?"}
    K -->|Không| G
    K -->|Có| L["Công bố phiên có định danh và giữ biên bản"]
    L --> M["Theo dõi lượt kế tiếp và độ mới sau phục hồi"]
```

Ba câu hỏi quyết định đường đi:

- **Còn dữ liệu để tiếp tục không?** Cần bằng chứng về retention, request hoặc cơ chế của tuyến, không chỉ thấy kết nối đã trở lại.
- **Phần nào cần xử lý lại?** Có thể là phần chưa nhận, phần đã nhận nhưng bị lọc, hoặc phần đã ghi mà chưa xác nhận. Ba trường hợp không dùng cùng một phép nối thêm.
- **Đích đang lưu sản phẩm gì?** Nhật ký giao nhận, bảng hiện trạng, staging và model phân tích có hạt khác nhau. Giao lại một bản tin có thể thêm một log hợp lệ nhưng không được tạo thêm một chứng từ trong bảng hiện trạng.

### 3.2. SAP Datasphere replication flow: không đồng nhất Resume và Restart

Trong tài liệu **Working With Existing Replication Flow Runs**, SAP phân biệt resume sau pause với restart từ đầu. Pause không dừng nguồn ghi nhận thay đổi; resume xử lý phần phát sinh theo cơ chế của tuyến. Với flow chạy theo lịch, cần phân biệt pause lịch với pause run; Restart Object không được hỗ trợ khi Delta Load Run là At Scheduled Time [1].

Stop cũng không có một hậu quả chung: với Initial Only, stop xóa runtime để lượt sau bắt đầu lại; với flow delta chạy theo lịch, **Stop Run with Clean Up** xóa runtime, còn **Stop Run without Clean Up** giữ runtime để lượt sau tiếp tục. Phải kiểm đúng lựa chọn được hệ thống hỗ trợ; không suy mọi stop đều giữ checkpoint hoặc đều bắt đầu lại [1].

Vì vậy, kế hoạch không được viết đơn giản “mất kết nối thì bấm Restart”. Phải ghi hành động áp vào flow, object hay lịch; hậu quả đối với baseline, target và continuity; bằng chứng nào phải giữ trước hành động. Kiểm tra hướng dẫn đúng phiên bản và kết nối, rồi thực hiện bằng tài khoản được phép trong môi trường được duyệt.

Tài liệu run settings phân biệt **On Delta Interval** với **At Scheduled Time**. Nhánh interval và nhánh chạy theo lịch không có cùng vòng đời: một run theo lịch xử lý phần delta sẵn có rồi hoàn tất, trong khi nhánh interval duy trì xử lý theo khoảng cấu hình [2]. Do đó, không lấy chữ Active hay Completed đơn lẻ làm điều kiện bắt kịp. Hồ sơ phải giữ cả cấu hình chạy và đối tượng đang xét.

### 3.3. Khi nguồn dùng ODP

Phải xác định đúng provider/context, queue, subscriber và subscription. Một consumer khác đang chạy tốt không chứng minh subscription cần phục hồi còn đủ chuỗi thay đổi. Tài liệu SAP về ODP nêu cơ chế phục hồi gắn với retention cấu hình được; hướng dẫn kiểm tra ODQMON nối queue với subscription/request và retention [3][4]. Không lấy một con số retention mặc định chung cho mọi nguồn.

Phân biệt tuyến trước khi dùng bằng chứng này: trong replication flow được tài liệu [4] mô tả, **ODP SAPI dùng ODP**, còn **CDS dùng RMS**, không phải ODP. Kết quả của một subscriber kiểm thử độc lập không chứng minh luồng CDS thực tế đã đi qua hàng đợi đó. Chỉ dùng ODQMON để kết luận cho đúng tuyến ODP đã xác nhận, không đồng nhất mọi trích xuất CDS với subscription ODP.

Trước reset hoặc tái khởi tạo, người có quyền phải xác minh phần còn đọc lại được, ảnh hưởng tới consumer đang dùng và thủ tục của đúng nguồn/đích. Nếu chuỗi cần thiết không còn hoặc không chứng minh được, ghi HOLD và chuyển sang kế hoạch được phê duyệt. Không xóa subscription, sửa trạng thái request hay đẩy con trỏ đi qua lỗ hổng để làm hết cảnh báo.

Các lượt L1/L2/L3 của DT-06 là nhật ký học tập, không phải TSN, request ID hoặc cửa sổ delta kỹ thuật của ODP. Triển khai thật cần bảng ánh xạ giữa lượt logic và request/biên nguồn tương ứng; không giả lập ODP bằng cách lọc giờ ghi sổ.

### 3.4. Lỗi một phần và công cụ theo dõi

Flows monitor của SAP Datasphere hỗ trợ xem lỗi chi tiết và tải run details để phân tích; phải đọc trạng thái ở cấp flow và các object liên quan [5]. Nếu nhiều object tạo nên một báo cáo, một object đã chạy lại không xác nhận những object còn lại cùng biên. Lưu bằng chứng trước/sau cùng định danh để tránh trộn log của hai lần chạy.

SAP KBA 3542106 mô tả **một tình huống cụ thể với nguồn S/4HANA và đích Azure Data Lake**: sau gián đoạn ở đích, một số partition lỗi còn package chờ trong khi partition khác vẫn chạy; tài liệu đưa hướng xử lý pause/resume cho phạm vi ấy [6]. Đây là ví dụ vì sao cần kiểm lỗi một phần, không phải lời khẳng định mọi sự cố mạng đều được sửa bằng thao tác đó. Chỉ áp dụng sau khi triệu chứng, tuyến và hướng dẫn tương ứng đã được xác minh.

### 3.5. Khi cần một baseline mới

Nếu không thể tiếp tục an toàn, phương án tái khởi tạo cần được thiết kế như một chuyển phiên có điều kiện:

- Giữ nguyên phiên công bố cũ hoặc thông báo không sẵn sàng theo chính sách; không thay âm thầm bằng tập đang nạp.
- Lưu hồ sơ thế hệ cũ: phạm vi, mapping/filter, phần đã áp dụng và lỗ hổng đã biết.
- Chốt phạm vi initial mới, điểm nối với thay đổi, tính nhất quán nguồn và cách xử lý thay đổi trong thời gian nạp.
- Kiểm tra ảnh hưởng tài nguyên, target, downstream và quyền trước thao tác có thể xóa hoặc tái tạo dữ liệu.
- Đối chiếu thế hệ mới bằng khóa/amount tại cùng biên; chỉ chuyển tiêu thụ sau cổng chấp nhận.
- Giữ liên kết sự cố cũ với run mới. Không cộng hai baseline vào cùng measure.

Một snapshot hiện tại có thể phục hồi được **hiện trạng** nhưng không tự tái tạo mọi trạng thái lịch sử đã mất. Nếu nhu cầu là xem chính xác báo cáo tại một mốc quá khứ, phải có snapshot hoặc lịch sử đủ để tái tạo mốc đó. Ghi rõ phần không thể chứng minh thay vì dùng ngày tải hiện tại làm bằng chứng quá khứ.

## 4. Ví dụ hoàn chỉnh: phục hồi DT-06 qua L2 và L3

### 4.1. Hợp đồng dữ liệu và bộ chứng từ

**Phạm vi cố định:** kỳ 06/2026, sổ 0L, múi giờ Việt Nam, đơn vị **triệu đồng**, cùng VND. Các dòng đều đã ghi sổ; không có thuế hoặc quy đổi tỷ giá. Measure là tổng giá trị có dấu của dòng doanh thu theo ngày hạch toán. Dấu âm của bản đảo đã nằm trong amount; không đổi dấu lần nữa và không loại riêng hóa đơn gốc khi đã cộng gốc cùng đảo.

**Khóa dòng trong ca:** hệ thống S1, công ty, năm tài chính 2026, số chứng từ và dòng. Sổ 0L đã được cố định trong contract; khi mở sang phạm vi khác phải kiểm lại hạt và khóa thực của nguồn, không tự bỏ chiều cần thiết.

| Nhãn trong bài | Công ty | Chứng từ/dòng | Giờ ghi sổ 30/06 | Ý nghĩa | Amount | Lượt dự kiến |
|---|---|---|---|---|---:|---|
| A-GOC | A | 61001/10 | 16:20 | INV-A | +120 | L1 |
| A-DAO | A | 61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| B-1 | B | 62001/10 | 17:40 | INV-B | +75 | L3 |
| B-2 | B | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

Các nhãn A-GOC/A-DAO/B-1/B-2 chỉ giúp đọc bài, không thay khóa nghiệp vụ đầy đủ.

- L1 chốt đến hết 17:00.
- L2 đọc sau 17:00 đến hết 17:30, nhưng quy tắc lọc dấu âm loại nhầm A-DAO.
- L3 đọc sau 17:30 đến hết 18:00, bị bỏ qua khi tác vụ dừng.
- Biên đối chiếu là **18:00**. Trước sửa, đích chỉ có A-GOC.

Đây là hai nguyên nhân độc lập trong cùng sự cố: **L2 sai quy tắc** và **L3 chưa chạy đủ**. Khôi phục kết nối chỉ giải quyết khả năng truyền; nó không tự vô hiệu hóa bộ lọc sai đã làm mất L2.

### 4.2. Vì sao tổng 120 trước sửa là bẫy?

| Phạm vi | Số dòng nguồn | Giá trị nguồn | Đích trước sửa | Đích trừ nguồn | Đích sau nạp bù đúng |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 120 | +120 | 0 |
| B | 2 | 120 | 0 | −120 | 120 |
| Tổng | 4 | 120 | 120 | 0 | 120 |

Tổng delta bằng 0 là kết quả của **+120 và −120 theo công ty**. Nó không chứng minh có đủ bốn dòng. Trước sửa có một dòng, không có tổng âm; sau sửa phải có bốn khóa, dương 240, âm −120 và ròng 120.

Không điều chỉnh thủ công A xuống 0 hoặc B lên 120 bằng một dòng bù tổng. Cách đó che nguyên nhân, mất liên kết tới A-DAO/B-1/B-2 và có thể cộng lặp khi dữ liệu thật được nạp sau đó.

### 4.3. Gói hồ sơ sự cố đã điền

```text
Incident: DT06-CONNECTION-01
Contract: DT06-REV-SIGNED-V1
Scope: S1; FY2026; kỳ 06/2026; ledger 0L; VND; triệu đồng
BusinessBoundary: 30/06/2026 18:00, múi giờ Việt Nam
ExpectedKeys: A/61001/10; A/61002/10; B/62001/10; B/62002/10
PublishedBefore: PUB-BEFORE, chỉ A/61001/10 = 120
KnownDefect1: L2 loại amount âm bởi FILTER-V1
KnownDefect2: L3 bị bỏ qua khi tác vụ dừng
RecoveryRule: FILTER-V2 bỏ điều kiện loại amount âm, giữ contract còn lại
PublicationGate: khóa + amount + dấu + công ty + lượt + quyền + replay
DecisionBeforeRecovery: HOLD công bố là số đầy đủ tới 18:00
```

Tên PUB-BEFORE và FILTER-V1/V2 là định danh logic do tình huống đặt. Hồ sơ thật cần technical ID, version triển khai, vị trí bằng chứng và actual có thẩm quyền. Không ghi đã quan sát trên SAP nếu mới tính fixture.

| Lượt | Kỳ vọng nguồn | Quan sát của sự cố | Điều chưa được suy ra | Bằng chứng cần giữ |
|---|---|---|---|---|
| L1 | A-GOC, +120 | Đích có đúng A-GOC | Không suy nguồn sau 17:00 không còn gì | Biên L1, khóa/amount đích và cấu hình dùng lúc đó |
| L2 | A-DAO, −120 | Bị FILTER-V1 loại, chưa có tại đích | Không coi 0 dòng sau filter là 0 thay đổi nguồn | Dòng bị loại hoặc dấu vết tương ứng đúng quyền, filter version, request/run |
| L3 | B-1/B-2, +120 | Lượt bị bỏ qua | Không ghi Completed chỉ vì lịch dự kiến đã qua | Lần dừng, lượt chưa thực hiện, phần đã nhận/ghi nếu có và lịch kế tiếp |

### 4.4. Chọn mốc phục hồi và sửa nguyên nhân

Trong fixture chuẩn, trạng thái đích có thể tin được là L1 với một khóa. Trước khi tiếp tục, người vận hành cần xác minh cơ chế được hỗ trợ để xử lý lại A-DAO và nhận B-1/B-2. Nếu nguồn vẫn bảo toàn phần này, chọn đường tiếp tục/đọc lại phù hợp consumer. Nếu nguồn đã xác nhận L2 ở tầng giao nhận nhưng tầng đích loại dòng, có thể cần xử lý lại từ tầng nhận hoặc thủ tục re-extraction được hỗ trợ; không hứa rằng Resume tự gửi lại phần đã bị lọc.

Thay FILTER-V1 bằng FILTER-V2 chỉ bỏ điều kiện sai về dấu âm, không mở rộng công ty, kỳ, quyền hay thêm mã tiền khác. Trước khi đưa quy tắc vào phạm vi phục hồi, thử bằng đúng A-DAO và chứng minh amount vẫn là −120. Giữ phiên bản cũ cùng quan sát lỗi, version mới cùng kết quả sửa và người phê duyệt theo quy trình dự án.

Không thay record mode dựa vào dấu tiền. A-DAO là một chứng từ đảo hợp lệ mới trong tập phát sinh. Nó không phải lệnh xóa A-GOC. Nếu nguồn gửi một biểu diễn kỹ thuật khác, phải dùng semantics được tài liệu hóa của tuyến đó để tạo đúng bốn dòng nghiệp vụ ở sản phẩm tiêu thụ.

### 4.5. Các trạng thái đi qua trong khi sửa

| Trạng thái | Khóa ở hiện trạng | Dòng vật lý/khóa phân biệt | Dương | Âm | Ròng | Quyết định |
|---|---|---|---:|---:|---:|---|
| Trước sửa | A-GOC | 1/1 | 120 | 0 | 120 | Chưa đầy đủ |
| Chỉ khôi phục L2 | A-GOC, A-DAO | 2/2 | 120 | −120 | 0 | Chưa công bố tới 18:00 vì thiếu B |
| L3 mới có B-1 | A-GOC, A-DAO, B-1 | 3/3 | 195 | −120 | 75 | Chưa đủ lượt L3 |
| L3 đủ B-1/B-2 | Cả bốn khóa | 4/4 | 240 | −120 | 120 | Qua cổng số liệu nếu field/nhóm đúng |
| Phát lại cùng phạm vi đúng | Vẫn cả bốn khóa | 4/4 | 240 | −120 | 120 | Qua cổng replay cho phạm vi đã thử |

Đừng dùng biến động 120→0→75→120 để kết luận phục hồi làm sai dữ liệu. Hai trạng thái giữa là ứng viên chưa đầy đủ. Cổng công bố ngăn người dùng hiểu chúng là số cuối cùng tới 18:00. Cũng không giữ tổng 120 cũ và thay nhãn thời gian thành 18:00 khi dữ liệu còn ở L1.

### 4.6. Mất kết nối giữa lượt L3: nhận lại không được sinh thêm doanh thu

Ca phụ này **độc lập** với đường phục hồi chuẩn: bắt đầu từ trạng thái đã có A-GOC/A-DAO, L3 ghi bền vững B-1 rồi kết nối mất trước khi bên điều phối xác nhận toàn lượt. Không giả định B-2 đã có hoặc B-1 chưa có.

Bằng chứng sau lỗi có thể là:

```text
L3 expected: B-1, B-2
L3 durable current readback: B-1 = 75; B-2 absent
L3 final acknowledgement: chưa xác minh
Candidate net: 75, không được công bố là đủ tới 18:00
```

Phục hồi theo giao thức của consumer và kiểm lại hai khóa. Nếu cùng B-1 được giao lại như một bản ảnh cho cùng khóa, hiện trạng vẫn phải có một B-1=75; B-2=45 được thêm khi thực sự nhận và áp dụng. Kết quả cuối là bốn dòng/120, không phải năm dòng/195.

Đây là yêu cầu kiểm thử của sản phẩm hiện trạng, không phải tuyên bố mọi bước của toàn hệ thống có bảo đảm exactly-once. Nhật ký giao nhận có thể ghi hai lần giao B-1; cần giữ chúng để giải thích phục hồi, nhưng không nối cả hai vào fact doanh thu hiện trạng. Cách hiện thực cụ thể phải phù hợp khóa, sequence/version, record mode và giao thức đã chọn. Không lấy SQL upsert tùy ý để thay checkpoint do SAP quản lý.

### 4.7. Các quyết định thiết kế và lý do

1. **Tách received, applied và published.** Nhờ đó có thể chỉ ra L2 đã bị lọc hoặc L3 đã ghi một phần, thay vì reset toàn bộ vì cùng một nhãn Failed. Phản ví dụ: coi thiếu acknowledgement là chưa ghi sẽ cộng lặp B-1.
2. **Giữ hóa đơn gốc và bản đảo như hai khóa riêng.** Measure đã lấy amount có dấu. Xóa A-GOC khi nhận A-DAO làm thay đổi tập chứng từ và mất khả năng truy ngược.
3. **Kiểm cả công ty lẫn tổng dương/âm/khóa.** Net 120 che được sai A/B, và một cặp bị nhân có thể vẫn giữ net 120. Không số kiểm soát đơn lẻ nào thay thế kiểm field theo khóa.
4. **Công bố một phiên đã qua cổng, không công bố theo từng lần giao.** Khôi phục L2 trước tạo tổng 0 hợp lệ cho trạng thái chưa đủ nhưng không đúng yêu cầu tới 18:00. Giao diện phải thể hiện phạm vi và độ mới thật.
5. **Giữ quan sát lỗi cùng retest, không thay thế bằng bản log đẹp hơn.** FILTER-V1 và dấu vết L3 dừng giải thích vì sao số từng sai; FILTER-V2 cùng các run mới chứng minh phần nào đã sửa. Người khác có thể kiểm tra lại mà không dựa vào lời kể của người xử lý.

### 4.8. Ma trận nghiệm thu đầu-cuối và nhánh ngoại lệ

Các quan sát dưới đây là **giả lập để học cách kết luận**, không phải log đã chạy trên SAP. Mỗi ca độc lập phải ghi baseline/version, không cộng chúng thành các thay đổi bổ sung.

| Cổng | Given và When | Kết quả bắt buộc | Quan sát mẫu và quyết định |
|---|---|---|---|
| G1 — bảo toàn hiện trường | Sự cố có L1, lỗi L2 và L3 bỏ qua; lập hồ sơ trước phục hồi | Có liên kết contract, flow/object, version lọc và trạng thái các tầng; không có secret | PUB-BEFORE/1 khóa/120 được giữ, L2 và L3 ghi riêng: PASS hồ sơ fixture |
| G2 — sửa lọc âm | Dùng đúng A-DAO qua FILTER-V2, giữ phạm vi | A-DAO còn amount −120; không đổi dấu hoặc biến thành delete A-GOC | Trả đúng khóa/−120, có version mới: PASS kiểm quy tắc mẫu |
| G3 — khôi phục L2 | Đích chỉ có A-GOC, lấy lại đúng phần bị loại | Hai khóa A, A=0, B chưa có; chưa công bố đủ tới 18:00 | Current hai khóa/0, publication vẫn HOLD: PASS nhánh trung gian |
| G4 — khôi phục L3 | G3 đã đạt, nhận B-1/B-2 theo thủ tục cho phép | B có hai khóa/120; toàn bộ 4 khóa, dương240/âm−120/ròng120 | Đạt bảng nguồn theo khóa và công ty: PASS fixture |
| G5 — lỗi giữa lượt | Baseline có hai khóa A; L3 chỉ commit B-1 rồi lỗi | Xác minh applied thực, tiếp tục mà không nhân B-1, nhận đủ B-2 | Sau tiếp tục có bốn khóa và B=120: PASS retest khi bằng chứng đúng |
| G6 — phát lại | Từ trạng thái hoàn chỉnh, giao lại cùng phạm vi | Hiện trạng và amount từng khóa không đổi; log vẫn nối lượt giao lại | Current 4/4/120 và đủ mọi field: PASS replay trong phạm vi mẫu |
| G7 — quyền | Dùng U-A/U-B/U-AB/U-0 trên số tổng, chi tiết và export | Đúng ma trận mục 5.3; không lộ dữ liệu ngoài quyền | Chỉ tính PASS nếu các đường thử có actual phù hợp, không mượn kết quả admin |
| G8 — công bố | Các cổng dữ liệu/replay/quyền cùng biên đạt | Phiên mới có manifest, actual, người xác nhận và phần còn giới hạn | Cho phép ký đúng phạm vi đã chứng minh; runtime chưa chạy ghi NOT_TESTED |

**Mẫu lưu lỗi và retest đã điền cho fixture:** các quan sát mô phỏng sau giữ cùng biên 18:00, không phải bằng chứng runtime SAP. Mỗi retest bắt đầu lại từ baseline nêu ở cột đầu; không sửa log lỗi hoặc cộng các ca vào nhau.

| Mã quan sát và baseline | Actual mô phỏng | Kết luận có phạm vi |
|---|---|---|
| G5-FAIL: hai dòng A và B-1 đã commit, thử append lại L3 | 5 dòng vật lý/4 khóa; B-1 hai bản; dương315/âm−120/ròng195 | FAIL áp dụng, giữ attempt lỗi |
| G5-RETEST: khôi phục lại đúng baseline hai dòng A và một B-1 bằng phương án thử đã duyệt; tiếp tục đúng cơ chế | 4 dòng/4 khóa; B-1=75 và B-2=45 mỗi khóa một bản; A0/B120; dương240/âm−120/ròng120; log giữ cả lần giao lại B-1 | PASS nhánh phục hồi giữa lượt của fixture, không tuyên bố exactly-once toàn tuyến |
| G7-FAIL: current đủ nhưng U-B còn đọc phiên cũ | Report/export U-B không có khóa B; U-AB vẫn có tile120 | FAIL đường tiêu thụ, chưa phát hành |
| G7-RETEST: sửa liên kết phiên trong mô phỏng, thử lại các đường đọc ở mục 5.3 | U-B đúng hai khóa B/75+45=120, không có A; U-A hai dòng A/0; U-AB bốn dòng/120; U-0 bị từ chối chi tiết và tổng hợp | PASS quyền fixture trên các đường đã mô phỏng; actual kết nối SAP vẫn NOT_TESTED |

**Ngoại lệ bắt buộc:** nếu kiểm tra cho thấy phần cần lấy lại không còn được bảo toàn, không đánh dấu L2/L3 hoàn tất chỉ vì target hiện vẫn có tổng 120. Giữ trạng thái thiếu, chặn chứng nhận đầy đủ và đánh giá baseline mới với điểm nối hợp lệ. Nếu không tái tạo được đúng biên 18:00, nói rõ giới hạn đó; một trạng thái nguồn hiện tại khác không thay thế được oracle lịch sử.

**Phiếu bàn giao mẫu `RECOVER-DT06-V2`:** gồm contract, bốn khóa nguồn và amount, bảng thiếu trước sửa, FILTER-V1/V2, ánh xạ các lượt phục hồi tới bằng chứng nguồn–consumer, bảng nghiệm thu G1–G8, replay và quyền. Người phụ trách nghiệp vụ ký công thức/số theo công ty; phát triển xác nhận khóa/quy ước bản đảo; phân tích giữ đối chiếu/quyền; vận hành giữ lần dừng, chạy bù, lịch kế tiếp và thời điểm công bố lại. Đây là phân công của tình huống, không phải tên role SAP chuẩn.

## 5. Quy trình phục hồi và công bố có thể kiểm tra lại

### 5.1. Tách nhật ký giao nhận khỏi bảng hiện trạng

Cấu trúc dưới đây là thiết kế logic cho fixture, không yêu cầu tạo bảng hệ thống SAP hay dùng các cột này làm con trỏ của connector:

```text
IncidentRecord
  incident_id, scope, source_route, consumer_object, boundary
  config_before, config_after, evidence_refs, current_decision

AttemptRecord
  incident_id, logical_batch, attempt_id, parent_attempt_id
  action, started_at, observed_at, actor_or_runtime_identity
  received_evidence, applied_evidence, unresolved_part
  expected_key_set, actual_key_set, decision, reason

CurrentDocument
  SourceSystem, CompanyCode, FiscalYear, AccountingDocument, Item
  SignedAmount, Currency, PostingDate, ReversalReference
  origin_evidence_for_current_state

PublicationManifest
  publication_id, contract_version, business_boundary
  current_state_version, control_results, permission_results
  approved_scope, remaining_limitations, approval_evidence
```

Có thể có nhiều AttemptRecord cho L3 nhưng CurrentDocument vẫn phải có bốn khóa cuối cùng. `origin_evidence_for_current_state` cần đủ để truy ngược phần tạo ra hiện trạng, không có nghĩa mọi cột kỹ thuật phải lộ cho mọi người xem.

Không chỉ lưu tổng số dòng mà connector báo. “Hai bản tin nhận” không đồng nghĩa “hai chứng từ mới”: một bản có thể là giao lại, after-image hoặc thông báo kỹ thuật. Cần tách count nguồn, count bản tin, count vật lý của hiện trạng và count khóa phân biệt của sản phẩm đang nghiệm thu.

### 5.2. Trình tự thao tác logic

```text
1. Xác định sự cố và đóng cổng chứng nhận đầy đủ cho phạm vi bị ảnh hưởng.
2. Giữ phiên đã công bố, log và cấu hình trước thay đổi.
3. Xác minh đúng tuyến, object và trạng thái nhận/áp dụng.
4. Đối chiếu khóa nguồn–đích tại cùng biên; liệt kê phần thiếu/sai.
5. Kiểm khả năng tiếp tục/đọc lại và phê duyệt kế hoạch phù hợp.
6. Sửa nguyên nhân tại tầng gây lỗi, tạo cấu hình có version.
7. Phục hồi theo cơ chế của consumer; giữ attempt cũ lẫn mới.
8. Đọc lại hiện trạng, so khóa/field/dấu/công ty và trạng thái từng lượt.
9. Chạy replay và quyền trong phạm vi được duyệt.
10. Chỉ công bố phiên mới sau khi các cổng đạt và có người xác nhận.
11. Kiểm lượt tiếp theo, độ mới và phạm vi chưa thử trước khi đóng hoàn toàn.
```

Bước 5 không phải xin phép lặp lại mọi phép đọc. Nó là cổng để không dùng một hành động có hậu quả bất ngờ như reset, xóa hoặc tái khởi tạo chỉ vì mất kết nối. Nếu người thực hiện không có quyền với hành động cần thiết, lập hồ sơ và chuyển đúng người có thẩm quyền; không dùng tài khoản rộng quyền để làm biến mất lỗi.

### 5.3. Quyền phải được thử lại sau phục hồi

Bản sao thu nhận có thể rộng hơn dữ liệu mà từng người dùng được phép xem. Không suy quyền nguồn tự bảo vệ mọi đường ở đích. SAP Datasphere có cơ chế data access control áp vào view để giới hạn dòng; cần kiểm đúng object được bảo vệ và đường tiêu thụ thực tế [7][8]. Trong bài, các vai trò dưới đây là danh tính giả lập.

DAC không thay thế kiểm soát quyền kỹ thuật trong space mô hình hóa: SAP nêu ranh giới thực thi khi view được chia sẻ sang space khác hoặc tiêu thụ bên ngoài, chẳng hạn qua SAP Analytics Cloud [7]. Vì vậy, preview của modeler/admin không phải bằng chứng nghiệm thu người dùng; kiểm mapping tiêu chí DAC và thử trên đúng đường tiêu thụ đã deploy [8].

| Danh tính | Sau sửa đúng | Trước sửa cần hiểu đúng | Đường phải kiểm |
|---|---|---|---|
| U-A | Hai dòng A, tổng 0 | Một dòng A-GOC, tổng 120 là thiếu bản đảo | Tổng, chi tiết, filter, truy ngược và export |
| U-B | Hai dòng B, tổng 120 | Không có dòng, không được tự mô tả thành hai dòng bù trừ tổng 0 | Cùng các đường đọc, không nhận khóa A |
| U-AB | Bốn dòng, tổng 120 | Một dòng/120 không đầy đủ | Tập khóa, công ty, dấu và giới hạn quyền hiện tại |
| U-0 | Không được xem chi tiết hoặc tổng hợp | Không dùng màn hình rỗng do lỗi mạng để chứng minh đã từ chối đúng quyền | Kiểm truy cập bị từ chối qua đường đã được phép thử |

U-B thấy tổng 120 không chứng minh người đó xem được A. U-A có tổng 0 không chứng minh không có dữ liệu. Chỉ dùng danh tính/phạm vi thử đã được phê duyệt; không mở quyền để ép số của người dùng khớp số admin.

### 5.4. Lượt kế tiếp và độ mới sau sửa

DT-06 chỉ cho dữ liệu tới 18:00, không cho thêm chứng từ sau đó. Vì vậy, bài không bịa một lượt kế tiếp “0 dòng” rồi nhận đã quan sát hệ thống bình thường. Kế hoạch vận hành cần ghi:

- Lịch hoặc interval nào tiếp theo theo cấu hình thật, run/object nào cần theo dõi.
- Biên mới kỳ vọng do nguồn/consumer cung cấp và phần đã áp dụng phải tiến ra sao.
- Trường hợp 0 dòng nghiệp vụ: cần trạng thái và bằng chứng continuity phù hợp, không chỉ một tổng không đổi.
- Định nghĩa độ mới, phép đo và ngưỡng đã được chủ yêu cầu chốt; không tự đặt SLA từ fixture.
- Ai xử lý nếu lặp lỗi lọc âm, backlog không giảm, quyền sai hoặc lịch không kích hoạt.

Khi chưa có actual lượt kế tiếp hoặc đo độ mới, giữ phần đó là chờ kiểm chứng. Có thể chấp nhận số liệu đã phục hồi **tới biên đã thử** mà chưa đóng mọi khía cạnh vận hành. Đừng ghi “đã khôi phục hoàn toàn và không thể trùng” từ một lần chạy bù thành công.

## 6. Bộ ca kiểm thử độc lập

### 6.1. Ma trận ca thử có số kỳ vọng

Mỗi ca bắt đầu lại từ baseline được nêu, không cộng kết quả các ca. Count hiện trạng bên dưới khác count bản tin giao nhận.

| Ca | Baseline/thao tác | Kết quả kỳ vọng hoặc dấu hiệu lỗi | Điều kiện quyết định |
|---|---|---|---|
| T01 | Nguồn tới 18:00, đích chỉ L1 | 1 khóa/120; A thừa120, B thiếu120 | FAIL đầy đủ dù tổng delta0 |
| T02 | Từ L1, phục hồi riêng L2 đúng | 2 khóa, dương120/âm−120/ròng0 | HOLD tới 18:00, không công bố số cuối |
| T03 | T02, L3 nhận đủ | 4 khóa, A0/B120, dương240/âm−120/ròng120 | PASS dữ liệu nếu field đúng |
| T04 | T02, L3 commit B-1 rồi mất kết nối | 3 khóa/75, B-2 thiếu | Không coi chưa xác nhận là chưa ghi |
| T05 | T04, tiếp tục/giao lại L3 đúng | B-1 chỉ một bản, thêm B-2; 4 khóa/120 | PASS khôi phục giữa lượt |
| T06 | Hoàn chỉnh, phát lại L2/L3 đúng semantics hiện trạng | 4 dòng/4 khóa, amount từng khóa không đổi | PASS replay phạm vi đã thử |
| T07 | Hoàn chỉnh, append L3 thêm một lần | 6 dòng vật lý/4 khóa, ròng240 | FAIL đếm tiền giao lại thành nghiệp vụ |
| T08 | Hoàn chỉnh, append cả bốn dòng thêm một lần | 8 dòng/4 khóa, dương480/âm−240/ròng240 | FAIL hiện trạng dù khóa phân biệt vẫn4 |
| T09 | Hoàn chỉnh, append lại riêng A-GOC và A-DAO | 6 dòng/4 khóa, dương360/âm−240/ròng120 | FAIL nhân cặp triệt tiêu dù net đúng |
| T10 | Khôi phục nhưng FILTER-V1 vẫn loại âm | Chỉ A-GOC/B-1/B-2, 3 khóa/ròng240 | FAIL quy tắc, không đổ hết lỗi cho mạng |
| T11 | Giữ bản đảo nhưng xóa A-GOC | 3 khóa, A−120/B120, ròng0 | FAIL đổi semantics phát sinh |
| T12 | Đảo dấu A-DAO thêm một lần | A240/B120, tổng360, không còn amount âm | FAIL mapping dấu |
| T13 | Bỏ B-2 sau phục hồi | 3 khóa, A0/B75, tổng75 | FAIL lượt L3 chưa đầy đủ |
| T14 | Gán nhầm A-DAO sang công ty B, các dòng khác đúng | 4 khóa, A120/B0, tổng120; dương/âm vẫn240/−120 | FAIL khóa và công ty; tổng/dấu chưa đủ |
| T15 | Nguồn không còn đủ chuỗi cần đọc lại | Chưa chứng minh phục hồi tới 18:00 | HOLD, đánh giá baseline mới có điểm nối |
| T16 | Staging đủ bốn khóa nhưng báo cáo vẫn PUB-BEFORE | Báo cáo 1 khóa/120 | FAIL công bố dù tầng nhận đã đủ |
| T17 | U-A/U-B/U-AB/U-0 đọc và export sau sửa | Đúng mục 5.3, không lộ ngoài quyền | PASS chỉ cho đường/danh tính có actual |
| T18 | Sửa trực tiếp tổng thành120 mà không có ba khóa thiếu | Tổng đúng, khóa/attempt không giải thích được | FAIL dấu vết và tính đầy đủ |

T14 còn cho thấy tổng dương/âm cũng không phải bằng chứng toàn năng. Bảng công ty và so field theo khóa mới bắt được bản đảo bị gán nhầm. Một bộ nghiệm thu tốt dùng nhiều phép kiểm bổ sung nhau, không tìm một con số thần kỳ.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao sai hoặc hậu quả | Cách sửa có bằng chứng |
|---|---|---|
| Chỉ kiểm tra ping/login rồi đóng sự cố | Đường kết nối có thể tốt nhưng L2 bị lọc và L3 chưa nạp | So phần nhận/áp dụng, khóa thiếu và phiên báo cáo |
| Đọc tiếp từ giờ chạy lại | Chứng từ cũ chưa tới đích bị bỏ qua | Dùng biên/checkpoint có thẩm quyền của tuyến |
| Resume rồi mặc định lấy lại mọi dòng đã lọc | Giao thức có thể đã đi qua phần đó ở nguồn | Xác minh khả năng xử lý lại đúng tầng, giữ run/filter version |
| Restart để thử cho nhanh | Có thể bắt đầu lại hoặc đổi baseline, mất continuity | Kiểm tài liệu, tác động và kế hoạch đã được phép |
| Xóa log cũ để dashboard chỉ còn lượt xanh | Mất quan sát lỗi và quan hệ nguyên nhân–sửa | Nối attempt cũ với retest, giữ lý do và phạm vi |
| Dùng net120 làm oracle duy nhất | A/B sai bù nhau, hoặc cặp bị nhân vẫn net120 | So công ty, count, khóa, dấu và amount theo khóa |
| Loại mọi amount âm | Mất chứng từ đảo hợp lệ A-DAO | Chốt semantics nguồn, sửa điều kiện lọc dấu |
| Coi bản đảo là delete hóa đơn gốc | Sai measure phát sinh và mất lịch sử chứng từ | Giữ cả hai khóa, giữ dấu có sẵn |
| Append bản tin giao lại vào bảng hiện trạng | B-1 hoặc toàn L3 bị cộng hai lần | Dùng cơ chế hiện trạng/replay phù hợp consumer và kiểm lại khóa |
| Đặt hoàn tất L3 khi mới nhận một phần | Phần chưa commit hoặc B-2 thiếu bị bỏ quên | Xác minh đầy đủ từng phần, chỉ xác nhận theo giao thức sau kiểm chứng |
| Thay thời điểm dữ liệu bằng giờ refresh UI | Che phiên thực còn ở L1 | Gắn nhãn phiên/biên công bố thật và trạng thái thiếu |
| Dùng kết quả admin để ký quyền | Không chứng minh U-A/U-B bị giới hạn đúng | Thử đúng danh tính, tổng/chi tiết/export và đường truy cập được duyệt |
| Nạp lại từ snapshot hiện tại rồi gọi là biên cũ | Không giữ được giá trị lịch sử nếu nguồn đã đổi | Dùng snapshot/lịch sử đủ tái tạo hoặc ghi rõ không chứng minh được |
| Chia tổng để chữa nhân dòng | Có thể net tạm đúng nhưng khóa và nhóm vẫn sai | Sửa cơ chế áp dụng/join, đối chiếu lại từng khóa |
| Công bố số0 ngay sau L2 như số cuối | B còn thiếu, toàn tập tới18:00 chưa đủ | Dùng cổng công bố và nhãn ứng viên chưa đầy đủ |
| Giữ credential trong incident log | Rò rỉ quyền không cần thiết cho việc đối soát | Lưu định danh/phiên bản được phép, che secret và giới hạn người đọc |

## Bài thực hành

Các bài độc lập, dùng DT-06 trừ khi nêu ca phụ. Đơn vị tiền vẫn là triệu đồng, cùng VND. Tự làm trước khi mở phần gợi ý.

### Bài 1 — Chọn đúng việc phải phục hồi

Đích chỉ có A-GOC=120. Nhóm vận hành thông báo kết nối đã trở lại; nguồn tới 18:00 có bốn dòng như mục 4.1.

1. Lập bảng chênh A/B/tổng, count và tổng dương/âm trước sửa.
2. Giải thích vì sao đọc tiếp chỉ sau 18:00 không giải quyết sự cố.
3. Nêu hai nguyên nhân phải xử lý riêng và bằng chứng tối thiểu trước khi chạy bù.

### Bài 2 — Gián đoạn giữa L3

Baseline đã có hai dòng A đúng. L3 áp dụng B-1=75 bền vững, rồi mất kết nối trước xác nhận toàn lượt. B-2 chưa có. Khi thử lại, hai bản B-1/B-2 có thể được giao lại theo thủ tục của consumer.

1. Tính trạng thái giữa lỗi và trạng thái đúng sau phục hồi.
2. Nếu append cả hai vào hiện trạng đang có B-1, count và tổng sai là bao nhiêu?
3. Viết một điều kiện Given–When–Then kiểm cả amount theo khóa và dấu vết của lần thử lại.

### Bài 3 — Tổng, count phân biệt và dấu vẫn có thể đánh lừa

X bắt đầu từ trạng thái hoàn chỉnh rồi append lại A-GOC cùng A-DAO. Y giữ bốn dòng nhưng đổi công ty của bản đảo A-DAO thành B. Các trường khác của Y giữ như bộ nguồn.

1. Tính số dòng vật lý, số khóa phân biệt, net và tổng dương/âm của X.
2. Tính A/B/tổng của Y, nêu khóa thiếu và khóa thừa theo contract.
3. Chọn bằng chứng bắt được từng lỗi mà không sửa amount nguồn.

### Bài 4 — Không còn đủ khả năng đọc lại

Đích vẫn chỉ có L1. Không có snapshot nguồn được giữ tại 18:00; nguồn có thay đổi sau 18:00 và nhóm chưa chứng minh còn chuỗi delta từ sau L1. Một người đề xuất chạy initial hiện tại, đổi tên thành “số tới 18:00” và xóa các run lỗi.

1. Có thể ký đề xuất này không? Phân biệt điều chưa biết với điều đã xác nhận mất.
2. Viết kế hoạch có điều kiện cho nhánh còn chuỗi và nhánh phải tạo baseline mới.
3. Nêu giới hạn lịch sử phải giữ trong biên bản và điều kiện dừng công bố.

### Bài 5 — Quyền và phiên công bố

Tầng current đã có đủ bốn khóa nhưng report/export của U-B vẫn đọc phiên cũ không có dòng B. U-A đọc được hai dòng A/tổng0; U-AB nhìn một tile tổng120. Nhóm muốn công bố vì tile đúng.

1. Vì sao chưa đủ cổng phát hành?
2. Nêu kết quả đúng cho bốn danh tính sau khi sửa đường tiêu thụ.
3. Viết GWT cho U-B và nêu chứng cứ để không lộ dữ liệu A trong quá trình xử lý.

### Bài 6 — Bàn giao phục hồi thay vì chỉ báo “đã chạy lại”

Soạn phiếu kết luận tối đa 12 dòng cho đường chuẩn DT-06 sau L2/L3 và replay. Phiếu phải có biên, khóa/số kiểm soát, version quy tắc, dấu vết, quyền, vai trò xác nhận, phạm vi chưa thử và kiểm tra lượt kế tiếp. Không bịa actual SAP, thời gian công bố hoặc một SLA chưa được cung cấp.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý sáu bài thực hành</summary>

**Bài 1.** Nguồn A0/B120/tổng120, đích A120/B0/tổng120; đích trừ nguồn lần lượt +120/−120/0. Đích có 1/1 dòng/khóa, dương120/âm0; nguồn 4/4, dương240/âm−120. Đọc sau18:00 bỏ ba dòng thiếu đều đã ghi trước hoặc tại biên đang đối chiếu. Phải sửa FILTER-V1 loại âm ở L2 và khôi phục phần L3 bị bỏ qua. Giữ contract, biên, khóa/amount, log từng lượt, trạng thái nhận/áp dụng, filter version và khả năng đọc lại; không coi mốc lịch là bằng chứng lượt đã chạy.

**Bài 2.** Giữa lỗi có A-GOC/A-DAO/B-1: 3 khóa, dương195/âm−120/ròng75. Đúng cuối là 4/4, dương240/âm−120/ròng120, B=120. Append B-1/B-2 vào tập giữa lỗi làm 5 dòng vật lý/4 khóa, dương315/âm−120/ròng195. GWT: Given hai khóa A và B-1 đã commit, B-2 chưa có, When phục hồi L3 theo thủ tục được duyệt và giao lại cùng B-1/B-2, Then current có đúng bốn khóa, B-1=75/B-2=45 một bản, tổng120; attempt mới nối attempt lỗi, có bằng chứng nhận–áp dụng–xác nhận và không sửa log cũ.

**Bài 3.** X có 6 dòng vật lý/4 khóa, dương360/âm−240/ròng120, A vẫn0/B120. Count vật lý so với distinct và count theo khóa phát hiện nhân cặp; chỉ net hay bảng công ty bỏ sót. Y có A120/B0/tổng120, dương240/âm−120 như chuẩn. Thiếu khóa `(S1,A,2026,61002,10)`, thừa `(S1,B,2026,61002,10)`. So tập khóa đầy đủ và field công ty bắt lỗi Y. Sửa tầng áp dụng hoặc mapping đúng nguyên nhân rồi retest, không tạo dòng bù, không chia tổng.

**Bài 4.** Không ký. “Chưa chứng minh còn chuỗi” chưa có nghĩa đã chắc chắn mất mọi dữ liệu, nhưng đã đủ để chặn việc tuyên bố phục hồi an toàn. Nhánh còn chuỗi: xác minh retention/biên, trạng thái đã áp dụng, sửa quy tắc và tiếp tục/đọc lại đúng cơ chế, so cùng18:00 và replay. Nhánh baseline mới: phê duyệt phạm vi/mốc mới, xử lý thay đổi trong thời gian initial, đối chiếu thế hệ mới, giữ phiên và hồ sơ cũ. Nếu không tái tạo được18:00 thì không gọi số hiện tại là số tại18:00; ghi rõ giới hạn lịch sử và chưa chứng nhận biên cũ. Không xóa run lỗi để thay bằng bằng chứng mới.

**Bài 5.** Current đủ không có nghĩa report/export đúng phiên. Tile120 của U-AB cũng có thể đúng ngẫu nhiên như trước sửa. Kết quả sau sửa: U-A hai dòng A/0; U-B hai dòng B/120; U-AB bốn dòng/120; U-0 bị từ chối chi tiết và tổng hợp. GWT: Given PUB-RECOVER đã gắn current đúng và U-B chỉ được B, When đọc tổng, drill-down, filter và export trong phạm vi thử, Then đúng hai khóa B62001/10 và B62002/10, amount75/45, tổng120, cùng biên/phiên, không có khóa hay tổng của A. Giữ technical correlation/phiên và số kiểm soát phù hợp quyền; đối soát rộng hơn do vai trò có quyền thực hiện, không gửi raw của A cho U-B.

**Bài 6.** Phiếu mẫu: “RECOVER-DT06-V2; contract DT06-REV-SIGNED-V1, kỳ06/2026,0L,VND triệu đồng, biên30/06 18:00 Việt Nam. Fixture sau khôi phục L2/L3:4 dòng/4 khóa, A0/B120, dương240/âm−120/ròng120; replay không đổi từng khóa. FILTER-V2 giữ số âm, nối FILTER-V1 và quan sát lỗi. Bàn giao attempt nhận–áp dụng, bảng thiếu trước sửa, các run phục hồi và manifest phiên đề nghị. Quyền kỳ vọng theo U-A/U-B/U-AB/U-0; actual runtime chưa chạy ghi NOT_TESTED. Nghiệp vụ ký công thức/công ty; phát triển khóa/bản đảo; phân tích đối soát/quyền; vận hành dừng/chạy bù/lịch. Chỉ chấp nhận phần fixture đã kiểm; chưa ký production, continuity sau biên hoặc SLA. Công bố sau actual các cổng đạt và người có thẩm quyền xác nhận; kiểm lịch kế tiếp theo cấu hình thật.” Có thể viết gọn hơn nhưng không bỏ điều kiện làm thay đổi ý nghĩa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phần đã nhận không thể luôn dùng làm phần đã áp dụng bền vững?
2. Vì sao đổi filter rồi Resume chưa đủ chứng minh lấy lại được L2?
3. Chứng từ đảo A-DAO khác một delete kỹ thuật ở điểm nào trong measure này?
4. Ca nào giữ đúng cả net120 và tổng dương/âm chuẩn mà vẫn sai công ty?
5. Nhật ký có hai lần giao B-1 có nhất thiết nghĩa bảng hiện trạng có doanh thu trùng không?
6. Khi nào cần đánh giá baseline mới, và vì sao nó không tự phục hồi lịch sử18:00?
7. Cần giữ những gì để một người khác kiểm chứng việc sửa mà không xem secret hoặc dữ liệu ngoài quyền?
8. Có thể xác nhận dữ liệu đúng tới18:00 nhưng vẫn chưa đóng phần vận hành nào của sự cố?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Nhận có thể trước validation/mapping/commit/công bố; request đủ vẫn có thể bị loại hoặc ghi một phần. Cần bằng chứng áp dụng đúng sản phẩm đích, không chỉ log truyền.
2. Nguồn hoặc connector có thể đã đi qua phần đó, trong khi filter loại ở tầng sau. Phải xác minh phần được bảo toàn và cơ chế đọc/xử lý lại được hỗ trợ.
3. A-DAO là một dòng nghiệp vụ mới amount−120; giữ cả gốc và đảo. Delete kỹ thuật có semantics theo giao thức, không được suy từ dấu tiền.
4. T14: chuyển nhầm công ty của A-DAO sangB. Dương240/âm−120/ròng120 vẫn đúng, nhưng A120/B0 và tập khóa sai.
5. Không. Raw/attempt log có thể giữ hai lần giao để truy vết; current phải giữ một trạng thái theo khóa/semantics đúng. Phải chỉ rõ đang đếm sản phẩm nào.
6. Khi không có hoặc không chứng minh được chuỗi tiếp tục phù hợp, cùng kế hoạch được duyệt. Baseline hiện tại có thể khác trạng thái18:00 và không mang mọi giá trị cũ đã mất.
7. Contract/version, định danh tuyến/run/object, biên, trạng thái từng tầng, log cần thiết, khóa/số kiểm soát và quan hệ attempt–retest. Chỉ chia sẻ phần người nhận được phép đọc, che token/credential và giới hạn raw.
8. Continuity với thay đổi mới sau biên, actual lượt kế tiếp, độ mới/SLA sau phục hồi, hiệu năng và mọi nhánh phục hồi/quyền chưa thử. Ghi riêng thay vì mở rộng một PASS có phạm vi.

</details>

## Checklist nghiệm thu hồ sơ phục hồi

- [ ] Đúng nguồn, edition/release, giao diện, consumer, flow/object và chế độ chạy.
- [ ] Biên nghiệp vụ, múi giờ, kỳ, sổ, đơn vị tiền và measure được chốt.
- [ ] Phân biệt phần nguồn giữ lại, phần nhận, phần áp dụng bền vững và phiên công bố.
- [ ] Log, cấu hình và phiên lỗi được giữ trước thao tác ảnh hưởng trạng thái.
- [ ] Có danh sách khóa thiếu/thừa và amount sai, không chỉ một tổng ròng.
- [ ] L2 bị lọc âm và L3 bị bỏ qua được xử lý đúng từng nguyên nhân.
- [ ] Khả năng tiếp tục/đọc lại được chứng minh; nếu thiếu thì HOLD và đánh giá kế hoạch mới.
- [ ] Resume, stop, restart hoặc tái khởi tạo được xét theo đúng tài liệu và thẩm quyền.
- [ ] Đường phục hồi chuẩn trả đúng bốn khóa DT-06, A0/B120 và dương240/âm−120/ròng120.
- [ ] Gián đoạn giữa lượt không làm nhân B-1 hoặc bỏ B-2.
- [ ] Phát lại giữ nguyên count/khóa/field, trong khi log vẫn ghi đúng lần giao lại.
- [ ] Bản đảo còn là dòng riêng, không bị loại âm, đảo dấu lần nữa hoặc xóa gốc.
- [ ] Mọi tổng, chi tiết và export của từng danh tính đúng quyền và cùng phiên.
- [ ] Phiên đang sửa không bị công bố như số đầy đủ tới18:00.
- [ ] Run mới, cấu hình sửa và retest nối về quan sát lỗi cũ với baseline rõ ràng.
- [ ] Có quyết định công bố, vai trò xác nhận và giới hạn NOT_TESTED nếu chưa chạy runtime.
- [ ] Lịch kế tiếp, continuity và độ mới sau phục hồi có người theo dõi, không bịa actual.
- [ ] Log/biên bản không chứa credential hoặc chia sẻ dữ liệu ngoài quyền.

## Tài liệu tham khảo

Các tài liệu SAP dưới đây hỗ trợ điểm sản phẩm cụ thể; phải chọn đúng phiên bản, connection, source/target và run settings của hệ thống thực. Bộ chứng từ DT-06 là tình huống học tập được cung cấp; sơ đồ, cổng nghiệm thu, mã hồ sơ và các ca độc lập là thiết kế minh họa, không phải tuyên bố đã thực thi trên SAP.

1. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US): phân biệt pause/resume/stop/restart và giới hạn theo run settings.
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): cấu hình chạy theo interval hoặc lịch và các điều kiện tương ứng.
3. [SAP Help — ODP Source System Connection](https://help.sap.com/docs/SUPPORT_CONTENT/bwdabc/3519028830.html?locale=en-US): subscriber/subscription và cơ chế phục hồi có retention cấu hình được.
4. [SAP Help — How to check ODQMON for Replication Flow Issues](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518531178.html): kiểm queue/subscription/request và phân biệt tuyến ODP SAPI với CDS dùng RMS trong replication flow.
5. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html): monitor theo space/flow, lỗi chi tiết và tải run details; không thay kiểm chứng nghiệp vụ.
6. [SAP KBA 3542106 — How to Re-trigger Failed Partitions in Replication flow](https://userapps.support.sap.com/sap/support/knowledge/en/3542106): partition/package sau gián đoạn đích ở tuyến S/4HANA → Azure Data Lake, không phải cách chữa chung cho mọi lỗi.
7. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/a032e51c730147c7a1fcac125b4cfe14.html?locale=en-US&state=PRODUCTION&version=cloud): thiết kế bảo vệ dữ liệu sau thu nhận.
8. [SAP Help — Apply a Data Access Control to a Graphical or SQL View](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/8f79fc80d6134a89a03837a205d340cd.html): quyền dòng ở view và đường người dùng tiêu thụ dữ liệu.

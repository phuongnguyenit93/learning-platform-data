# Kiểm tra dự báo thu từ hóa đơn mở khi khách thay đổi ngày hứa trả

## 1. Mục tiêu và phạm vi

Khi khách hàng đổi ngày hứa trả, câu hỏi của người quản lý ngân quỹ là: khoản tiền sẽ còn được dự báo vào ngày cũ hay đã chuyển sang ngày mới? Câu hỏi của kế toán công nợ lại là: hóa đơn còn mở bao nhiêu và đã có thanh toán thật chưa? Hai câu hỏi liên quan nhưng phải được kiểm tra riêng.

Sau bài học, người học cần:

- Phân biệt ngày đến hạn, ngày dự báo và ngày hứa trả.
- Xác định lời hứa nào đang có hiệu lực đối với đúng hóa đơn.
- Kiểm tra thay đổi từ dữ liệu Collections đến dòng tiền và báo cáo theo giải pháp đã triển khai.
- Chứng minh việc dời ngày không làm tăng số tiền phải thu, không tạo tiền thực tế và không tính thêm cùng một khoản thu.
- Đánh giá ảnh hưởng của ngày thu mới đến số dư tiền dự kiến.
- Khoanh vùng sai lệch ở nguồn, tích hợp hoặc bộ lọc báo cáo.

Bài thuộc SAP Functional, kết nối AR, Collections và Cash Management để kiểm chứng quy trình nghiệp vụ. Các ví dụ là giả định học tập, chưa có thực thi SAP. Mã công ty, invoice và promise trong bài là nhãn minh họa; người học phải ghi khóa thực tế của sandbox khi chạy.

Không mặc định mọi edition hoặc release có cùng chức năng Promise to Pay và cùng cách đưa dữ liệu vào dự báo. Nếu chỉ có ghi chú liên hệ khách hàng, chưa được coi đó là đối tượng lời hứa đã tích hợp với Cash Management.

## 2. Bốn loại ngày phải tách biệt

| Loại ngày | Ý nghĩa | Thay đổi ngày hứa trả có tự chứng minh trường này đổi không? |
| --- | --- | --- |
| Ngày đến hạn hóa đơn | Thời hạn thanh toán theo dữ liệu và điều khoản của công nợ | Không |
| Ngày hứa trả | Ngày khách cam kết trả một số tiền cụ thể | Đây là nội dung cần cập nhật/ghi nhận |
| Ngày dự báo thu | Ngày được nguồn và quy tắc dự báo sử dụng | Phải kiểm tra theo giải pháp và dẫn xuất |
| Ngày thực nhận/ngày giá trị | Ngày phản ánh khoản thu thật theo chứng từ và dữ liệu ngân hàng | Chưa có khi chỉ nhận lời hứa |

Một khách nói “tôi sẽ chuyển tiền ngày 24” không tự có nghĩa doanh nghiệp đã đồng ý gia hạn hợp đồng đến ngày 24. Nếu nghiệp vụ có thỏa thuận thay đổi điều khoản, đó là một thay đổi riêng cần căn cứ và quy trình phù hợp.

Tương tự, ngày khách khởi tạo chuyển tiền và ngày tiền có giá trị tại ngân hàng có thể khác nhau. Khi thu thập lời hứa, cần thống nhất ngày đang ghi có ý nghĩa gì trong quy trình của doanh nghiệp.

Ví dụ giả định:

```text
Ngày đến hạn hóa đơn: 15/12
Ngày khách hứa ban đầu: 18/12
Ngày khách hứa mới: 24/12
Ngày đánh giá: 16/12
Chưa có khoản thu thực tế
```

Tại 16/12, hóa đơn vẫn có thể là khoản quá hạn theo ngày 15/12. Lời hứa ngày 24 không tự xóa tình trạng đó. Dự báo có thể dùng ngày 24 nếu thiết kế hỗ trợ và dữ liệu đã cập nhật, nhưng đây vẫn là tiền dự kiến.

## 3. Xác định đường xử lý của hệ thống đích

### 3.1. Không đồng nhất mọi đối tượng có tên Promise to Pay

Trước thực hành, xác nhận:

- Sản phẩm, edition và release.
- Đang dùng Collections Management của FI-AR, ứng dụng Collections mới, FI-CA hay giải pháp tích hợp khác.
- Đối tượng nào lưu lời hứa; có liên kết invoice/item hay chỉ ghi chú ở customer.
- Lời hứa được thay đổi tại chỗ hay phải rút/thay bằng bản mới tùy trạng thái.
- Điều kiện nào làm bản mới có hiệu lực.
- Cash Management có tiêu thụ ngày/số tiền của lời hứa không và qua đường nào.

SAP có tài liệu tích hợp nguồn cho One Exposure liệt kê Promise to Pay của Collections Management. Điều này cho thấy một đường tích hợp được hỗ trợ trong kịch bản tương ứng, không chứng minh rằng mọi công ty hoặc mọi ứng dụng lời hứa trong hệ thống đều đã bật đường đó. [SAP Help — Integration with Source Applications in the Central System](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/83996156f5b61d58e10000000a4450e5.html)

Bài tập chính giả định đã xác nhận đường tích hợp phù hợp có thể phản ánh lời hứa có hiệu lực vào dự báo. Nếu sandbox không đáp ứng, vẫn kiểm tra được AR và lịch sử lời hứa, nhưng phải ghi “chưa xác minh cập nhật dự báo” thay vì tuyên bố đạt toàn bộ ca.

### 3.2. Phiếu xác nhận giải pháp

| Nội dung | Dữ liệu cần điền |
| --- | --- |
| Hệ thống / release | Giá trị đang vận hành |
| Company code / customer | Định danh đúng của hóa đơn |
| Đối tượng lời hứa | Tên ứng dụng/đối tượng và khóa |
| Liên kết hóa đơn | Company code, năm, số chứng từ, khoản mục hoặc khóa tương ứng |
| Trạng thái đủ hiệu lực | Giá trị thực tế theo giải pháp |
| Cách đổi ngày | Sửa, thay thế, withdraw/adjust hoặc đường được hỗ trợ |
| Nguồn dự báo | FI open item, tích hợp promise hoặc nguồn khác |
| Đích phân tích | One Exposure và ứng dụng tiêu thụ, nếu có |
| Cơ chế cập nhật | Trực tiếp/theo job/deferred; phạm vi đã kích hoạt |
| Nguyên tắc không tính lặp | Cách phản ánh invoice và lời hứa trong báo cáo sử dụng |
| Quyền thao tác | Người cập nhật và người kiểm tra |
| Thời điểm kiểm tra | Thời gian nguồn, xử lý và chạy báo cáo |

Không dùng một transaction code của hệ thống on-premise để viết thành hướng dẫn bắt buộc cho Public Edition. Không dùng quy trình FI-CA để giải thích trạng thái của lời hứa FI-AR nếu chưa xác nhận đó là nhánh đang dùng.

### 3.3. Tính năng có tài liệu không đồng nghĩa cấu hình đã hoàn tất

SAP đã mô tả Promise-to-Pay Integration cho việc cập nhật dự báo theo dữ liệu promised/paid của lời hứa trong tài liệu SAP S/4HANA 1709. Khi dùng tài liệu này, phải hiểu đây là mô tả theo phiên bản, rồi kiểm tra hành vi và cấu hình của release hiện tại. [SAP — What’s New in SAP S/4HANA 1709, Promise to Pay Integration](https://help.sap.com/doc/b870b6ebcd2e4b5890f16f4b06827064/1709%20000/en-US/WN_OP1709_EN.pdf#page=107)

Không đặt tiêu chí rằng bắt buộc phải có thêm một dòng nguồn promise tách biệt. Một giải pháp có thể cập nhật biểu diễn dự báo liên quan đến invoice theo thiết kế. Cần quan sát khóa nguồn, ngày và số tiền tại đích trước khi xác định dạng record mong đợi.

Tương tự, không suy rằng bật bất kỳ công cụ dữ liệu tiền mới nào cũng bao gồm lời hứa. Ví dụ, tài liệu Cash Register của Public Edition 2602 nêu giới hạn nguồn accounting tại thời điểm phát hành, trong đó có ngoại lệ promise to pay. Cần đọc đúng tài liệu của release và đường tích hợp đang dùng. [SAP Help — New App: Schedule Jobs for Cash Register, 2602](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/5a6f688c66fb4a2a8b396315e805615d.html)

## 4. Kiểm tra hóa đơn mở trước khi sửa lời hứa

Dự báo thu phải dựa trên nghĩa vụ còn tồn tại và dữ kiện đúng. Trước khi đổi ngày, ghi trạng thái gốc:

| Nhóm | Thông tin cần xác minh |
| --- | --- |
| Nhận diện | Hệ thống nguồn, company code, năm, chứng từ, khoản mục |
| Đối tác | Customer/BP và phạm vi công ty |
| Giá trị | Số tiền gốc, đồng tiền, số còn mở hoặc vị thế công nợ liên quan |
| Ngày | Posting date, baseline/due date, planning date có thể xem |
| Trạng thái | Mở/cleared, residual item, chứng từ đảo |
| Các khoản liên quan | Credit memo, partial payment, khoản on-account, dispute |
| Lời hứa | Các bản cũ/mới, ngày, số tiền, trạng thái và quan hệ |
| Dự báo hiện tại | Tập dòng, ngày, tổng tiền, bộ lọc và thời điểm |

Không chỉ tìm hóa đơn bằng số tham chiếu ghi trên email khách hàng. Một tham chiếu có thể xuất hiện ở nhiều company code, năm hoặc khách khác nhau. Khóa đầy đủ giúp tránh dời nhầm khoản thu.

### 4.1. Số còn mở không phải lúc nào cũng chỉ đọc từ một dòng invoice

Trong ca thanh toán một phần, invoice gốc có thể còn mở toàn bộ trong khi khoản payment credit cũng còn mở. Nếu chỉ nhìn invoice, người dùng có thể dự báo quá cao.

Ví dụ độc lập:

```text
Invoice Nợ customer: 30 triệu, còn mở
Partial payment Có customer: 12 triệu, còn mở và có liên hệ với invoice
Vị thế công nợ của nghĩa vụ sau phân tích: 18 triệu
```

Cần kiểm tra liên kết và thiết kế xử lý, không tự trừ mọi khoản Có của khách khỏi invoice đang xem. Khoản Có đó có thể thuộc nghĩa vụ khác.

Nếu dùng residual item, trạng thái và khóa khoản còn phải thu sẽ khác. Ghi rõ khoản mục hiện hành nào được lời hứa mới bao phủ; không giữ liên kết tới invoice đã clear rồi giả định luôn đúng.

### 4.2. Lời hứa không phải thanh toán

Việc tạo hoặc đổi lời hứa, trong phạm vi ca học chỉ thay thông tin kỳ vọng thu tiền, không tạo bút toán Nợ BANK/Có AR.

Vì vậy, sau khi đổi ngày phải kiểm tra:

- BANK không tăng chỉ vì lưu lời hứa.
- AR không bị clear hoặc giảm do chính thao tác đổi ngày.
- Số tiền gốc và ngày đến hạn chỉ đổi nếu có nghiệp vụ riêng được chấp thuận.
- Chưa có actual cash flow chỉ từ một lời hứa tương lai.

Nếu xuất hiện journal entry, cần xác định nó đến từ nghiệp vụ nào khác hoặc quy trình tích hợp nào, không mặc định đó là kết quả bình thường của việc khách đổi ngày.

## 5. Xác định lời hứa đang có hiệu lực

### 5.1. Một lời hứa cần nhiều hơn ngày

Một đặc tả lời hứa đủ dùng cho dự báo cần nêu:

```text
Ai hứa / người liên hệ:
Customer và company code:
Invoice/item được bao phủ:
Số tiền và đồng tiền:
Ngày hứa trả hoặc lịch nhiều kỳ:
Bản ghi/lần hứa:
Trạng thái hiệu lực:
Ngày và người ghi nhận:
Lý do thay đổi:
Bằng chứng liên hệ:
Liên kết tới bản trước/sau:
```

Một ghi chú “khách sẽ trả cuối tháng” chưa đủ để kiểm thử chính xác ngày và số tiền. Cần làm rõ phạm vi cam kết theo quy trình nghiệp vụ trước khi nhập.

Nếu khách hứa trả cho nhiều invoice, phải biết số tiền phân bổ cho từng invoice. Không gán toàn bộ lời hứa tổng vào từng hóa đơn.

### 5.2. Thay đổi tại chỗ hay tạo bản thay thế?

Trong Process Receivables của nhánh FI-AR được SAP mô tả, khả năng sửa thuộc tính phụ thuộc trạng thái và loại lời hứa; khi rút lời hứa hoặc đưa lời hứa mới, lịch sử cũ vẫn có ý nghĩa. Không giả định mọi lời hứa đều có thể sửa ngày trực tiếp. [SAP Help — Promise to Pay, Process Receivables](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1582d65378024308e10000000a174cb4.html)

Cách làm cho sandbox:

1. Đọc trạng thái hiện tại và các payment đã liên quan.
2. Xác nhận thao tác được hỗ trợ ở trạng thái đó.
3. Ghi lý do khách đổi cam kết.
4. Thực hiện sửa hoặc thay thế theo chức năng.
5. Đọc lại bản có hiệu lực và bản cũ.
6. Kiểm tra dữ liệu dự báo sau cập nhật.

Nếu chức năng không cho sửa vì đã có incoming payment hoặc lời hứa đã được đánh giá, không dùng một thao tác khác để lách trạng thái. Cần chọn đường xử lý đúng với nghiệp vụ và tài liệu của hệ thống.

### 5.3. Draft chưa phải bản mới đã có hiệu lực

Trong ứng dụng Receivables Management được SAP mô tả cho Public Edition, Withdraw and Adjust Promise có thể rút bản cũ và tạo bản mới ở trạng thái draft; người dùng còn phải hoàn thiện bản mới theo quy trình. Không thể lấy việc tạo draft làm bằng chứng dự báo đã chuyển sang ngày mới. [SAP Help — Withdrawing and Adjusting a Promise to Pay](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/06b7f7125c2042528ae96b701f8af1a0.html)

Ở nhánh khác, tên trạng thái có thể khác. Hồ sơ phải ghi giá trị thật, thời điểm có hiệu lực và hành động còn thiếu. Đừng dịch mọi trạng thái thành “đã xác nhận” rồi dùng chung cho mọi giải pháp.

### 5.4. “Confirmed” có thể mang nghĩa kỹ thuật riêng

Trong Collections Management FI-AR, SAP mô tả chương trình confirmation cho lời hứa có invoice đã clear. Tài liệu lưu ý sau confirmation, reset clearing hoặc reversal không còn cập nhật lời hứa theo cùng cách trước đó. Vì vậy, “confirmed” ở nhánh này không nên được hiểu đơn giản là khách vừa xác nhận sẽ trả tiền. [SAP Help — Confirming Promises to Pay](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/02191c54f807f47de10000000a174cb4.html)

Khi đọc log hoặc trao đổi giữa Collections và Treasury, nêu rõ:

- Xác nhận thông tin từ khách trong nghiệp vụ liên hệ.
- Trạng thái của đối tượng lời hứa trong ứng dụng.
- Bước confirmation kỹ thuật theo quy trình hệ thống, nếu có.

Ba nội dung đó có thể khác nhau.

## 6. Lập kỳ vọng dự báo trước khi chạy

### 6.1. Kỳ vọng theo nghiệp vụ

Với một invoice 30 triệu, chưa có khoản thu và khách chỉ đổi ngày từ 18 sang 24:

```text
Số tiền phải thu còn lại: 30 triệu
Thu dự báo của cùng nghĩa vụ: vẫn 30 triệu
Ngày thu dự báo mong muốn theo lời hứa có hiệu lực: 24
Ngày cũ 18: không tiếp tục đóng góp thêm 30 triệu của cùng nghĩa vụ
Actual vì thao tác đổi ngày: 0
```

Đây là yêu cầu kiểm chứng cho thiết kế hỗ trợ lời hứa, không phải lời khẳng định mọi hệ thống tự chuyển ngày ngay khi lưu.

Có ba kết quả cần phân biệt:

| Kết quả quan sát | Cách hiểu |
| --- | --- |
| Lời hứa mới đúng; forecast vẫn ngày cũ | Chưa đạt yêu cầu cập nhật dự báo hoặc thiết kế chưa tiêu thụ lời hứa |
| Forecast ngày mới đúng; AR bị thay ngày đến hạn không có căn cứ | Dự báo có thể đúng nhưng nghiệp vụ công nợ bị thay sai |
| Forecast có cả ngày cũ và mới, cùng 30 triệu được cộng | Có nguy cơ tính trùng; cần xem nguồn/góc nhìn/hiệu lực |

### 6.2. Certainty level không biến lời hứa thành actual

Tích hợp FI dùng các mức như `REC_N` cho receivable forecast và `ACTUAL` cho actual trong phạm vi SAP mô tả. Phải xem giá trị thực tế của dòng và đường tích hợp; không tự đặt một certainty code cho promise nếu chưa được xác nhận. [SAP Help — Integration of Accounting Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/87d0fa56cf3a495ce10000000a4450e5.html)

Một lời hứa có thể làm kỳ vọng thu cụ thể hơn, nhưng chưa phải tiền ngân hàng. Không tự đổi nó thành `ACTUAL`, cũng không gán tỷ lệ chắc chắn 100% chỉ vì khách đã gọi điện.

Nếu doanh nghiệp dùng xác suất thu trong một mô hình quản trị khác, phải ghi rõ đó là giả định của mô hình và giữ riêng số tiền danh nghĩa. Bài này không dùng xác suất hoặc trọng số.

### 6.3. Số dòng vật lý không phải tiêu chí duy nhất

Không bắt buộc kết quả phải đúng một record mang số tiền 30 triệu. Dữ liệu có thể phân tách theo nguồn, kỳ hứa, account assignment hoặc góc nhìn của triển khai.

Tiêu chí tốt hơn là:

- Tập dòng đúng khóa nguồn và đúng phạm vi.
- Tổng thu còn dự báo của nghĩa vụ đúng 30 triệu.
- Phân bố ngày đúng cam kết đang có hiệu lực.
- Dòng cũ không tiếp tục cộng thêm vào cùng báo cáo hiện hành.
- Số tiền actual và AR được đối chiếu riêng.

Nếu xem lịch sử hoặc snapshot, bản ngày cũ có thể vẫn được quan sát. Cần phân biệt dữ liệu lịch sử với dự báo hiện hành.

## 7. Tình huống thực hành chính: khách dời thu 30 triệu từ ngày 18 sang ngày 24

### 7.1. Dữ kiện và giả định

Ca học giả định `LQ05`, tất cả bằng VND:

| Dữ kiện | Giá trị |
| --- | --- |
| Company code | LQ05 |
| Customer | C-L05 |
| Invoice học tập | INV-L05 |
| Ngày ghi invoice | 01/12/2026 |
| Ngày đến hạn | 15/12/2026 |
| Số tiền invoice còn phải thu | 30.000.000 |
| Lời hứa ban đầu P1 | Trả đủ 30.000.000 ngày 18/12/2026 |
| Thời điểm ghi nhận P1 | 10/12/2026 |
| Khách đổi cam kết | 16/12/2026 |
| Lời hứa mới P2 | Trả đủ 30.000.000 ngày 24/12/2026 |
| Ngày đến hạn sau đổi lời hứa | Vẫn 15/12/2026 |
| Khoản thu thật đến mốc đổi lời hứa | Chưa có |
| Số dư tiền đầu lịch dự báo, cuối 17/12 | 40.000.000 |
| Khoản chi độc lập đã có kế hoạch | 25.000.000 ngày 20/12 |
| Mức tiền tối thiểu để đánh giá kế hoạch trong bài | 20.000.000 |

Giả định:

- P1 và P2 thuộc cùng invoice; P2 thay cam kết P1 theo đường xử lý được hỗ trợ.
- Chỉ P2 là cam kết hiện hành sau khi hoàn tất thao tác.
- Sandbox có đường tích hợp đã được xác nhận để phản ánh lời hứa vào dự báo.
- Không có thuế, tỷ giá, chiết khấu, partial payment, credit memo hoặc dispute trong ca chính.
- Không có memo record cho cùng khoản thu.
- Dùng đúng các ngày đã cho; chưa xét dịch ngày theo calendar.
- Khoản chi 25 triệu chỉ dùng để phân tích ảnh hưởng thanh khoản, không thay đổi do khách dời ngày.
- 40 triệu là số dư cơ sở của lịch dự báo; các số dư sau đó là số dự kiến, không phải xác nhận ngân hàng thực tế.
- Không có thay đổi điều khoản thanh toán của invoice.

Các mã invoice/promise là nhãn học tập. Khi chạy, ghi company code, năm, chứng từ, khoản mục và ID đối tượng thật.

### 7.2. Các mốc cần kiểm tra

```text
M0: Chưa có lời hứa, invoice còn mở
    Xác nhận baseline dự báo theo thiết kế đã chọn

M1: P1 có hiệu lực
    Kiểm tra thu dự báo 30 triệu ngày 18

M2: Khách đổi ngày; P2 đã hoàn tất và có hiệu lực
    Kiểm tra thu dự báo 30 triệu ngày 24
    P1 không tiếp tục cộng thêm tiền trong dự báo hiện hành

M3: Phân tích lịch tiền dự kiến sau đổi ngày
    Đánh giá số dư từ 18 đến 24
```

Baseline M0 có thể dùng ngày đến hạn hoặc quy tắc khác trong giải pháp. Không tự mặc định mọi ứng dụng luôn lấy ngày 15. Trong ca, mục tiêu chính là so M1 với M2 theo cơ chế lời hứa đã xác nhận.

### 7.3. Yêu cầu tự làm

1. Ghi dữ liệu nguồn cần chụp tại M1 trước thay đổi.
2. Nêu thao tác đổi lời hứa cần kiểm tra theo trạng thái; không tự chọn sửa tại chỗ.
3. Lập kết quả dự kiến cho invoice, lời hứa, forecast và BANK tại M2.
4. Tính dự báo tiền theo lịch cũ và lịch mới ở các ngày 18, 20 và 24.
5. Tìm khoảng thiếu so với mức 20 triệu.
6. Chỉ ra dấu hiệu tính trùng P1/P2 hoặc invoice/promise.
7. Lập bảng quan sát sau cập nhật, kèm khóa và bộ lọc.
8. Nêu kết luận khi chỉ thấy draft P2 hoặc forecast chưa đổi ngày.

Không ghi “đã kiểm thử SAP” nếu mới hoàn thành phép tính.

## 8. Tự đối chiếu tình huống chính

### 8.1. Trước thay đổi

Tại M1, cần có bằng chứng:

- Invoice đúng C-L05, LQ05, còn phải thu 30 triệu.
- Due date vẫn 15/12.
- P1 áp dụng đúng invoice, 30 triệu, ngày 18/12, đủ trạng thái hiệu lực theo giải pháp.
- Tập dòng forecast hiện hành có tổng thu 30 triệu ở ngày 18 theo thiết kế lời hứa.
- Chưa có actual từ chính nghĩa vụ này.

Nếu invoice đã có partial payment ngoài giả định, dừng dùng bộ số ca chính và xác định lại số còn phải thu. Không bỏ qua khoản thu chỉ để đáp ứng bảng đáp án.

### 8.2. Sau thay đổi

Tại M2, kết quả nghiệp vụ dự kiến:

| Đối tượng | Trước đổi | Sau đổi hoàn tất |
| --- | --- | --- |
| Invoice phải thu | 30 triệu | 30 triệu |
| Due date | 15/12 | 15/12 |
| Lời hứa hiện hành | P1, ngày 18 | P2 hoặc bản sửa hợp lệ, ngày 24 |
| Tiền dự báo còn thu | 30 triệu | 30 triệu |
| Ngày forecast mong muốn | 18/12 | 24/12 |
| Khoản thu actual phát sinh do đổi ngày | 0 | 0 |
| Bút toán BANK do đổi ngày | Không có | Không có |

Nếu giải pháp sửa cùng một đối tượng thay vì tạo P2, ghi ID thật và log thay đổi. Không bắt buộc phải có hai ID khác nhau chỉ vì bài dùng nhãn P1/P2 để minh họa.

Phép kiểm tra số tiền:

```text
Dự báo còn thu trước đổi = 30.000.000
Dự báo còn thu sau đổi   = 30.000.000
Chênh do riêng đổi ngày  = 0
```

Phép kiểm tra theo ngày:

```text
Ngày 18: phần thu của nghĩa vụ này trong lịch hiện hành = 0
Ngày 24: phần thu của nghĩa vụ này trong lịch hiện hành = 30.000.000
```

Các giá trị này là kỳ vọng của thiết kế ca, không phải yêu cầu xóa vật lý mọi record lịch sử ngày 18.

### 8.3. Ảnh hưởng đến lịch tiền

Đơn vị: triệu VND. Bảng thể hiện số dư dự kiến cuối từng mốc và giữ nguyên các yếu tố khác.

| Mốc | Lịch cũ: thu ngày 18 | Lịch mới: thu ngày 24 | Giải thích |
| --- | ---: | ---: | --- |
| Cuối 17/12 | 40 | 40 | Cùng số dư cơ sở |
| Cuối 18/12 | 70 | 40 | Lịch mới chưa nhận 30 |
| Cuối 20/12 | 45 | 15 | Cùng chi 25; tiền thu mới chưa tới |
| Cuối 23/12 | 45 | 15 | Chưa có dòng khác trong giả định |
| Cuối 24/12 | 45 | 45 | Lịch mới mới cộng khoản thu 30 |

Tính riêng:

```text
Lịch cũ:
40 + 30 - 25 = 45 triệu

Lịch mới, sau chi ngày 20 và trước thu ngày 24:
40 - 25 = 15 triệu

Sau thu ngày 24:
15 + 30 = 45 triệu
```

Với mức tối thiểu 20 triệu của bài:

```text
Khoảng thiếu dự kiến = 20 - 15 = 5 triệu
```

Đổi ngày không làm giảm tổng thu đến cuối ngày 24 trong giả định, nhưng làm xuất hiện khoảng thiếu so với ngưỡng trong các ngày 20–23. Chỉ so tổng tháng có thể bỏ sót nhu cầu này.

Đây là phân tích dự kiến. Chưa có bằng chứng rằng ngân hàng thực tế đã thu hoặc chi đúng các ngày đó.

### 8.4. Một kết quả sai do tính trùng

Nếu báo cáo cộng 30 triệu ngày 18 và thêm 30 triệu ngày 24 cho cùng invoice:

```text
40 + 30 - 25 + 30 = 75 triệu
```

Số dư 75 triệu cao hơn lịch đúng 45 triệu một khoản 30 triệu. Cần tìm:

- P1 còn đóng góp sau khi P2 có hiệu lực.
- Invoice forecast nguyên vẹn được cộng thêm với promise forecast mà không xử lý quan hệ.
- Memo record trùng nghĩa vụ.
- Hai nguồn hoặc hai bộ dữ liệu lịch sử bị tổng hợp chung.
- Bộ lọc đang hiển thị nhiều view hoặc thời điểm không đồng nhất.

Không xóa một dòng chỉ vì số tiền trùng. Trước hết chứng minh chúng thuộc cùng nghĩa vụ và cùng phạm vi báo cáo.

### 8.5. Một kết quả sai do mất toàn bộ dự báo

Nếu P1 đã bị rút nhưng P2 còn draft hoặc chưa được tích hợp, có thể không còn khoản thu 30 triệu trong báo cáo đang dùng.

Tại thời điểm đó, không được ghi “khách không còn nợ” hoặc “khách đã hủy thanh toán”. Phải ghi rõ nguồn lời hứa chưa hoàn tất hoặc dự báo chưa phản ánh cam kết mới. AR vẫn cần kiểm tra độc lập.

Nếu P2 đã có hiệu lực nhưng đích chưa cập nhật, phân biệt khoảng chờ xử lý với lỗi đã xác minh bằng log và thời gian.

## 9. Thực hiện kiểm tra trên sandbox

### 9.1. Chuẩn bị bằng chứng trước đổi

Ghi hoặc xuất vừa đủ:

1. Invoice/item, số còn mở, due date và dữ liệu liên quan.
2. P1: ID, số tiền, ngày, trạng thái, invoice liên kết và lịch sử.
3. Tập dòng forecast trước đổi cùng bộ lọc.
4. Số dư tiền cơ sở và các dòng chi dùng trong lịch.
5. Thời điểm lấy dữ liệu và múi giờ.
6. Chế độ cập nhật của đường tích hợp.

Không thay đổi nhiều trường cùng lúc nếu mục tiêu chỉ thử đổi ngày. Nếu đồng thời thay amount, invoice, bank hoặc currency, sẽ khó chứng minh nguyên nhân của kết quả.

### 9.2. Ghi nhận cam kết mới

Từ thông tin khách cung cấp, xác nhận lại:

- Đúng invoice hay tổng nhiều invoice?
- Trả toàn bộ hay một phần?
- Đồng tiền nào?
- Ngày là ngày khách chuyển hay ngày dự kiến tiền có giá trị?
- Có thay điều khoản thanh toán hay chỉ đổi kỳ vọng thu?
- Cam kết cũ được thay thế thế nào?

Sau đó dùng chức năng phù hợp với trạng thái hiện tại. Lưu lý do và lịch sử để người kiểm tra biết khách đổi cam kết, không diễn giải như lỗi nhập liệu ban đầu.

Với ứng dụng có draft, hoàn tất các bước tạo bản có hiệu lực theo quyền và quy trình đã triển khai. Đọc lại sau lưu; không chỉ dựa thông báo màn hình.

### 9.3. Kiểm tra đường cập nhật

Chuỗi kiểm tra:

```text
Invoice đúng
   ↓
Lời hứa mới có hiệu lực và đúng liên kết
   ↓
Sự kiện/tích hợp đã được nhận
   ↓
Flow có ngày/số tiền phù hợp
   ↓
Báo cáo dùng đúng view và phạm vi
```

Ghi:

| Mốc | Bằng chứng |
| --- | --- |
| Lưu nguồn | ID, trạng thái, thời gian |
| Tiếp nhận cập nhật | Cơ chế/job/lần xử lý nếu có |
| Hoàn tất xử lý | Log, thông báo lỗi/bỏ qua |
| Đọc dòng đích | Ngày, amount, source reference và thời điểm |
| Chạy báo cáo | Variant, bộ lọc và tổng sau drill-down |

Không mặc định mọi thay đổi promise phải được sửa bằng chạy Flow Builder của FI. Cần xác định đúng cơ chế tích hợp của đối tượng và release trước khi yêu cầu xử lý lại.

### 9.4. Kiểm tra ứng dụng Cash Management

Cash Flow Analyzer cung cấp tổng hợp cash position, liquidity forecast và actual; có thể drill-down sang chi tiết. Khi kiểm tra đổi ngày, phải chọn đúng loại báo cáo và cách hiển thị, không dùng một ô số dư cuối tháng thay toàn bộ lịch ngày. [SAP Help — Cash Flow Analyzer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/cd6705281eef4230b81ef5a7b1ec54ee.html)

Ghi bộ lọc:

```text
Company code:
Khoảng ngày:
Loại ngày đang sử dụng:
Currency / cách quy đổi:
Cash Flow View for Accounting:
Certainty level:
Customer / source / reference nếu có:
Bank account và nhóm chưa gán:
Planning level/group:
Liquidity item/hierarchy:
Snapshot:
Các bộ lọc hiệu lực/reconciliation/release nếu áp dụng:
```

Để kiểm thử LQ05, nên xem khoảng đủ bao gồm cả 18 và 24, sau đó drill-down từng ngày. Nếu chỉ xem ngày 18, việc dòng biến mất chưa chứng minh nó đã xuất hiện đúng ở 24.

### 9.5. Kiểm tra dòng chi tiết

Check Cash Flow Items hỗ trợ xem thông tin nguồn và chứng từ, amount và account assignment để truy ngược từ báo cáo. Dùng khóa nguồn để xác nhận dòng của đúng invoice, không chỉ tìm 30 triệu. [SAP Help — Check Cash Flow Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ac319d8fa4ea4624b40a58d23e3c4627/c76d8054f87c033de10000000a441470.html)

Với mỗi dòng hoặc tập dòng, ghi:

- Hệ thống gốc và source application hiển thị.
- Tham chiếu invoice/promise và khoản mục nếu công cụ cho phép.
- Ngày dùng cho forecast, posting date liên quan nếu có.
- Amount và transaction currency.
- Certainty level, flow type theo đường tích hợp.
- Planning level/group, liquidity item.
- Bank account hoặc trạng thái chưa gán.
- Dấu vết hiệu lực/lịch sử nếu có.

Nếu invoice chưa biết ngân hàng thu, dòng có thể chưa nằm dưới một bank account cụ thể theo thiết kế. Khi tìm, kiểm tra cả nhóm chưa gán trước khi kết luận thiếu dữ liệu.

## 10. Kiểm tra lỗi theo từng lớp

| Triệu chứng | Câu hỏi cần trả lời trước | Hướng điều tra |
| --- | --- | --- |
| P2 chưa thấy sau lưu | Bản mới có còn draft, lỗi lưu hoặc sai đối tượng? | Hoàn tất nguồn trước khi xét đích |
| P2 đúng nhưng forecast vẫn 18 | Có hỗ trợ/đã bật tích hợp? Bản có hiệu lực? Xử lý đã chạy? | Nguồn, phạm vi, log và mode cập nhật |
| Ngày 18 mất, ngày 24 chưa thấy | Có lọc sai ngày/view hoặc bank chưa gán? | Mở rộng đúng phạm vi rồi tìm theo khóa |
| Có cả 18 và 24 trong hiện hành | Hai dòng cùng nghĩa vụ hay hai nghĩa vụ? | Hiệu lực P1/P2, invoice/promise, memo, snapshot |
| Forecast thành 60 triệu | Có cộng hai biểu diễn 30 triệu? | Tổng hợp theo nghĩa vụ và nguồn |
| Forecast giảm còn 0 | Lời hứa mới có mất hiệu lực hoặc invoice đã clear thật? | Kiểm tra nguồn và trạng thái công nợ |
| AR due date bị đổi thành 24 | Có nghiệp vụ gia hạn riêng không? | Lịch sử sửa trường và thẩm quyền |
| Actual xuất hiện sau đổi lời hứa | Có khoản thu thật hay phân loại sai? | Chứng từ ngân hàng/AR và source |
| Tổng tháng đúng nhưng thiếu tiền ngày 20 | Báo cáo có che lịch trong kỳ không? | Xem theo ngày và delta/balance đúng mục đích |
| Khách trả rồi mà forecast còn nguyên | Payment đã gán invoice chưa? Dữ liệu đã cập nhật chưa? | Liên kết thanh toán, amount paid, flow và timing |

### 10.1. Báo cáo trống không đồng nghĩa nghĩa vụ bằng 0

Màn hình có thể trống vì:

- Khoảng ngày không bao gồm ngày mới.
- Certainty level hoặc planning level bị loại.
- Bank account filter bỏ dòng chưa gán.
- Snapshot cũ chưa có P2.
- View hiện tại khác view được dùng trước đổi.
- Người dùng không có quyền dữ liệu cần xem.
- Tích hợp chưa hoàn tất.

Kết luận nên ghi ở mức bằng chứng: “Không thấy trong variant X tại thời điểm Y với bộ lọc Z”, sau đó nêu lớp còn cần xác minh.

### 10.2. Job hoàn tất chưa đủ chứng minh đúng ngày

Đọc cả bộ chọn và log. Một lần xử lý thành công có thể không chọn đúng company code, nguồn hoặc chứng từ của ca.

Nếu có chế độ deferred, cần ghi điều kiện và thời điểm cập nhật đã cấu hình. Không chờ vô hạn rồi coi chờ thêm là cách sửa mọi lỗi; khi đã có bằng chứng chứng từ không được chọn, phải giải quyết phạm vi.

Không mass rebuild dữ liệu chỉ vì người thử chưa mở rộng filter từ 18 sang 24.

### 10.3. Snapshot cũ cần được đọc như lịch sử

Một snapshot trước ngày đổi có thể vẫn phản ánh P1 ngày 18. Đó có thể là đúng mục đích lịch sử. Không yêu cầu snapshot cũ thay theo P2.

Khi so trước/sau:

- Ghi thời điểm dữ liệu nguồn của mỗi bản.
- Dùng cùng đồng tiền, phạm vi và góc nhìn.
- Phân biệt live/current với snapshot.
- Không cộng hai snapshot thành hai khoản thu.
- Nếu chức năng snapshot chưa được bật, dùng bằng chứng trước/sau của ca thử và ghi giới hạn; không bịa dữ liệu quá khứ.

## 11. Khi khách trả một phần hoặc hứa nhiều kỳ

### 11.1. Tách số đã thu khỏi số còn hứa

Ví dụ độc lập, không cộng vào LQ05:

```text
Invoice ban đầu: 30 triệu
Khoản thu đã xác minh/gán đúng nghĩa vụ: 12 triệu
Số còn phải thu: 18 triệu
Cam kết mới: trả 18 triệu ngày 29/12
```

Kỳ vọng kinh tế sau nhận tiền và cập nhật:

```text
Actual đã thu: 12 triệu
Forecast còn thu: 18 triệu
Tổng đã thu + còn phải thu của nghĩa vụ: 30 triệu
```

Không tiếp tục dự báo 30 triệu cộng thêm actual 12 triệu thành 42 triệu nếu không có nghiệp vụ tăng nghĩa vụ.

SAP mô tả incoming payment có thể cập nhật amount paid và các thông tin liên quan của lời hứa FI-AR với điều kiện trạng thái nhất định. Vì vậy, cần kiểm tra payment đã được gán và lời hứa còn thuộc phạm vi cập nhật, thay vì tự sửa số paid theo email khách. [SAP Help — Updating Incoming Payments in Promises to Pay](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1b82d65378024308e10000000a174cb4.html)

Các số trên là yêu cầu phân tích, không khẳng định hệ thống sẽ luôn hiển thị đúng một flow 18 triệu. Cần kiểm tra tổng và quan hệ của tập dòng sau partial payment/residual theo thiết kế.

### 11.2. Tiền đã vào nhưng chưa clear invoice

Nếu đã nhận 12 triệu ở ngân hàng nhưng chưa xác định/gán cho invoice, không được tự kết luận invoice còn 18 triệu chỉ vì customer nói đã chuyển.

Cần phân biệt:

1. Tiền đã được xác nhận ngân hàng.
2. Đã nhận dạng đúng customer.
3. Đã gán đúng invoice hoặc nghĩa vụ.
4. Amount paid của lời hứa đã cập nhật.
5. Forecast còn thu đã phản ánh trạng thái đó.

Một khoản customer on-account hoặc G/L chưa rõ vẫn cần xử lý. Không bỏ forecast invoice để tránh trùng bằng thao tác tay nếu chưa biết khoản tiền thuộc nghĩa vụ nào.

### 11.3. Lịch hai kỳ

Ví dụ độc lập:

| Kỳ | Ngày hứa | Số tiền |
| --- | --- | ---: |
| 1 | 24/12 | 12.000.000 |
| 2 | 29/12 | 18.000.000 |
| Tổng | | 30.000.000 |

Nếu khách chỉ đổi kỳ 2 sang 31/12, kỳ 1 không tự đổi theo. Tổng vẫn 30 triệu, nhưng lịch phải giữ đúng phần 12 triệu ở ngày 24 và dời 18 triệu sang ngày 31.

Ở nhánh Collections FI-AR, SAP có chức năng phân bổ lời hứa cho invoice và installment trong quy trình được mô tả. Phải xác nhận phương pháp phân bổ và đối tượng thực tế của giải pháp. [SAP Help — Creating Promises to Pay](https://help.sap.com/docs/SAP_ERP_SPV/cc6ef3a3f7414dff94a7e24e677d5637/1882d65378024308e10000000a174cb4.html)

Không dời toàn bộ invoice 30 triệu nếu khách chỉ đổi một kỳ 18 triệu. Nếu công cụ dự báo không hỗ trợ lịch này như yêu cầu, ghi giới hạn và thiết kế xử lý được dự án chấp thuận; không tuyên bố một ngày đại diện là tương đương hai kỳ.

### 11.4. Phần chưa được khách hứa không tự biến mất

Giả sử invoice còn 30 triệu nhưng khách chỉ hứa 20 triệu. Cần làm rõ 10 triệu còn lại:

- Chưa có cam kết ngày.
- Đang tranh chấp.
- Có credit memo chờ xác minh.
- Được hứa bằng một cam kết khác.
- Hay do nhập thiếu.

Không tự xóa 10 triệu khỏi AR hoặc forecast chỉ vì lời hứa mới thấp hơn số còn nợ. Ngày cho phần chưa hứa và cách biểu diễn phụ thuộc thiết kế dự báo; cần đặc tả rồi thử, không tự giả định phần đó luôn theo ngày promise hoặc luôn theo due date.

## 12. Lời hứa quá ngày, bị rút hoặc nhập sai

### 12.1. Không tự động dời ngày sang hôm nay

Nếu ngày 24 đã qua mà chưa có tiền, dự báo ngày 24 cần được đọc theo chính sách xử lý quá hạn của hệ thống. Không mặc định SAP luôn dời dòng sang ngày hiện tại hoặc luôn coi tiền đã về.

Quy trình kiểm tra:

1. Xác nhận chưa có payment thật nhưng chưa gán.
2. Kiểm tra trạng thái invoice và lời hứa.
3. Đọc kết quả đánh giá nếu giải pháp có sử dụng.
4. Ghi nhận khách có đưa cam kết mới hay chưa.
5. Cập nhật theo chức năng và chính sách được chấp thuận.
6. Đối chiếu forecast hiện hành và lịch sử.

Ngày promised vượt qua không phải chứng từ nhận tiền.

### 12.2. Broken và withdrawn không phải cùng một sự kiện

Khách đổi cam kết trước khi đến ngày khác với khách không thực hiện sau hạn. Dù cả hai có thể dẫn đến một lời hứa mới, lịch sử Collections cần phản ánh đúng sự kiện.

Không dùng void để che việc khách đổi ngày nếu đó là một cam kết thật đã có. Với ứng dụng Public Edition được SAP mô tả, void dành cho lời hứa không hợp lệ do dữ liệu tạo sai và có quy tắc riêng về trạng thái/draft. Cần chọn đúng lý do và hành động của giải pháp. [SAP Help — Voiding a Promise to Pay](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/b4bd588d2cb841039f682991b374786d.html)

Trong hồ sơ, ghi rõ “khách thay đổi ngày”, “nhập nhầm ngày”, “khách rút cam kết” hay “không trả theo cam kết”. Không gom thành một lý do chung chỉ để dễ thao tác.

### 12.3. Rút lời hứa không xóa công nợ

Nếu lời hứa bị rút, invoice vẫn phải được đối chiếu. Cần xác định dự báo quay về cơ sở nào hoặc được giữ ngoại lệ ra sao trong thiết kế.

Không đặt kỳ vọng rằng khi rút promise thì invoice sẽ biến mất, đã trả hoặc mất quyền đòi nợ. Đây là trạng thái khác nhau của dữ liệu Collections và nghĩa vụ AR.

### 12.4. Chứng từ đảo hoặc reset clearing

Nếu trước đó payment đã làm invoice clear, sau đó bị đảo/reset, cần kiểm tra lại:

- Số còn mở của nghĩa vụ.
- Lời hứa còn nhận cập nhật không.
- Amount paid và trạng thái hiện tại.
- Forecast được tái lập hoặc điều chỉnh theo đường hỗ trợ.
- Actual bị đảo hoặc dữ liệu ngân hàng liên quan.

Không giả định mọi trạng thái promise tự phục hồi sau reset. Đặc biệt, phải đọc điều kiện confirmation của nhánh đang dùng và chứng minh bằng log.

## 13. Bộ kiểm thử cho thay đổi ngày hứa trả

| Ca thử | Mục tiêu | Bằng chứng đạt yêu cầu |
| --- | --- | --- |
| Đổi từ ngày sớm sang muộn, giữ nguyên amount | Chỉ thay thời điểm dự kiến | Tổng forecast còn thu không đổi; ngày cũ không tính thêm |
| Đổi từ muộn sang sớm | Kiểm tra chiều thay đổi ngược | Dòng chuyển đúng ngày, không chỉ xử lý dời muộn |
| P2 còn draft | Phân biệt bản nháp với hiệu lực | Kết quả phù hợp trạng thái; chưa tuyên bố ngày mới đã áp dụng |
| Lời hứa chỉ cho một phần invoice | Không mất phần chưa hứa | Tổng nghĩa vụ và lịch từng phần giải thích được |
| Hai invoice cùng customer | Không đổi sai khoản | Khóa item và phân bổ đúng |
| Cùng số tham chiếu ở hai công ty | Kiểm tra phạm vi | Chỉ đối tượng được giao thay đổi |
| Đã có partial payment | Không dự báo lại phần đã thu | Payment/AR/promise/forecast có cầu nối |
| Đã có actual nhưng chưa clearing | Tách nhận tiền và phân bổ | Không tự giảm nghĩa vụ chưa xác định |
| Bản cũ và mới cùng còn nhìn thấy | Kiểm tra tính lặp | Lịch hiện hành đúng; lịch sử được đọc riêng |
| Snapshot trước đổi | Bảo toàn ý nghĩa lịch sử | Không nhầm snapshot cũ với current |
| Lời hứa hết ngày | Phân biệt overdue với actual | Không tự tạo tiền; xử lý theo quy trình |
| Tích hợp chưa chạy/lỗi | Khoanh vùng timing | Nguồn đúng, log/phạm vi và kết quả sau xử lý rõ |

Đây là yêu cầu kiểm thử của bài, không phải cam kết các ca sẽ đều tự động xử lý đúng trên mọi hệ thống.

Khi thử một ca, ghi kỳ vọng trước, thao tác chính xác, quan sát sau và sai lệch. Không đánh dấu đạt chỉ từ một tổng tiền đúng nếu invoice liên kết hoặc ngày đang sai.

## 14. Bài tập mở rộng độc lập

Các ca sau độc lập với LQ05; không cộng chúng vào số dư 45 triệu của ca chính.

### 14.1. Đề bài

**Ca A — tổng tháng không đổi.** Khách dời thu 50 triệu từ ngày 19 sang ngày 28. Cả hai ngày cùng tháng. Báo cáo tháng không thay đổi. Có thể kết luận không ảnh hưởng ngân quỹ không? Cần xem thêm gì?

**Ca B — hai hóa đơn.** Invoice A 20 triệu và B 10 triệu cùng customer. Khách đổi lời hứa cho B từ ngày 22 sang 27, còn A giữ nguyên ngày 22. Lập lịch thu đúng và giải thích vì sao không dời cả 30 triệu.

**Ca C — thu một phần.** Invoice 30 triệu; đã xác nhận 12 triệu thuộc invoice, phần còn lại 18 triệu hứa trả ngày 29. Hãy nêu bộ số actual/forecast cần đối chiếu và dữ liệu cần kiểm tra nếu invoice gốc vẫn mở 30 triệu.

**Ca D — hứa ít hơn số nợ.** Invoice còn 40 triệu, khách hứa 25 triệu ngày 26. Không có payment hoặc credit memo. Treasury đang loại toàn bộ 15 triệu còn lại khỏi forecast. Hãy chỉ ra thiếu sót và yêu cầu làm rõ.

**Ca E — thay bản nháp.** P1 ngày 18 đã withdrawn. Chức năng tạo P2 ngày 24 nhưng P2 vẫn draft. Người dùng báo dự báo đã đổi xong. Cần kiểm tra và kết luận thế nào?

**Ca F — sửa ngày đến hạn để làm forecast đúng.** Khách chỉ đổi ngày hứa từ 18 sang 24. Người dùng sửa due date invoice từ 15 sang 24 để báo cáo hiển thị đúng ngày thu. Vì sao kết quả chưa đủ chấp nhận?

**Ca G — hai dòng 30 triệu.** Một dòng nguồn invoice, một dòng memo record; cùng ngày 24. Chưa biết hai dòng có cùng nghĩa vụ hay không. Có được xóa memo ngay không?

### 14.2. Gợi ý tự đối chiếu

**Ca A.** Chưa thể kết luận. Xem lịch ngày/tuần, các khoản chi giữa hai ngày, số dư cơ sở và ngưỡng tiền nội bộ. Tổng tháng bằng nhau có thể che một khoảng thiếu trước khi khoản thu mới đến. Tách dữ liệu dự kiến khỏi actual ngân hàng.

**Ca B.** Ngày 22 thu dự báo của A là 20 triệu; ngày 27 thu dự báo của B là 10 triệu. Tổng 30 triệu. Kiểm tra ID lời hứa, liên kết invoice/item và phân bổ. Không chọn toàn customer rồi dời cả hai nếu cam kết chỉ áp dụng cho B.

**Ca C.** Kỳ vọng kinh tế: actual 12 triệu, forecast còn 18 triệu, tổng đã thu+còn phải thu 30 triệu. Nếu partial payment để invoice gốc mở, cần xem cả credit payment, tham chiếu và quan hệ. Nếu residual item, tìm khoản residual hiện hành. Không chỉ đọc dòng invoice 30 triệu rồi dự báo tiếp 30.

**Ca D.** Lời hứa 25 triệu không làm mất nghĩa vụ 15 triệu. Cần xác định lý do phần chưa hứa, cơ sở ngày dự báo và chính sách xử lý. Nếu chưa có dữ kiện, đánh dấu phần chưa có cam kết thay vì coi bằng 0. Không phát sinh write-off hay credit memo từ lời hứa thấp hơn.

**Ca E.** Đọc trạng thái hiệu lực P2, thông tin được lưu và đường cập nhật. Bản draft không tự chứng minh cập nhật hoàn tất. Xác nhận P1 có còn đóng góp không và P2 có được tiêu thụ chưa; sau hoàn tất mới kiểm tra ngày 18 và 24 ở đích. AR vẫn đối chiếu riêng.

**Ca F.** Thao tác đã thay cơ sở công nợ mà chưa có dữ kiện về gia hạn. Nó có thể làm báo cáo đúng ngày mong muốn nhưng che tình trạng quá hạn hoặc tác động quy trình khác. Cần giữ riêng nghiệp vụ lời hứa và thay điều khoản; sửa bằng quy trình phù hợp, đọc lịch sử và đối chiếu lại.

**Ca G.** Chưa được. So nguồn gốc, người tạo, tham chiếu, mô tả, invoice liên quan, thời điểm và mục đích memo. Nếu cùng nghĩa vụ, xử lý hiệu lực theo quy trình; nếu khác nghĩa vụ, phải giữ cả hai dù số tiền giống nhau. Không dùng amount+date làm khóa duy nhất.

## 15. Hồ sơ bằng chứng và tiêu chí nghiệm thu

### 15.1. Mẫu hồ sơ

```text
Mã ca:
Sản phẩm / edition / release:
Company code / customer:
Thời điểm và múi giờ:

Invoice/item:
Số tiền gốc / đồng tiền:
Vị thế còn phải thu:
Due date trước / sau:
Chứng từ payment/credit/residual liên quan:

Lời hứa trước:
ID / ngày / amount / trạng thái:
Invoice được bao phủ:
Thời điểm có hiệu lực:

Lời hứa sau:
ID / ngày / amount / trạng thái:
Cách thay đổi và lý do:
Liên kết bản cũ/mới:
Bước draft/activation còn thiếu nếu có:

Tích hợp:
Nguồn / phạm vi:
Cơ chế cập nhật / lần xử lý:
Log và thời điểm:

Dự báo trước / sau:
Khóa nguồn / tập dòng:
Ngày và tổng amount:
Certainty / planning / liquidity item:
Bank account hoặc chưa gán:
Variant / view / khoảng ngày / currency:
Snapshot hoặc tùy chọn khác:

Đối chiếu:
Kỳ vọng:
Quan sát:
Tổng nghĩa vụ không tính lặp:
Ảnh hưởng lịch tiền:
Sai lệch và việc tiếp theo:
```

Không cần thu thập toàn bộ thông tin của khách hàng. Bằng chứng chỉ cần đủ để tái hiện ca, xác nhận đúng nghĩa vụ và giải thích ngày/số tiền.

### 15.2. Bảng nghiệm thu LQ05

| Hạng mục | Kỳ vọng | Quan sát thực tế |
| --- | --- | --- |
| Invoice còn phải thu | 30 triệu | Người học điền |
| Due date sau đổi | Vẫn 15/12 | Người học điền |
| Cam kết hiện hành | 30 triệu ngày 24/12 | Người học điền |
| Hiệu lực P1/P2 | Không có hai cam kết cùng cộng tiền của nghĩa vụ | Người học điền |
| Forecast ngày 18 | Không còn cộng 30 triệu của ca trong current view | Người học điền |
| Forecast ngày 24 | Có tổng 30 triệu của ca theo thiết kế | Người học điền |
| Actual do đổi ngày | 0 | Người học điền |
| BANK do đổi ngày | Không phát sinh tăng | Người học điền |
| Lịch tiền 20–23 | 15 triệu dự kiến | Người học điền |
| Thiếu so với ngưỡng 20 triệu | 5 triệu dự kiến | Người học điền |

Nếu chưa thực hiện, ghi “chưa xác minh trên SAP”. Nếu chỉ một phần được xác minh, nêu rõ phần đó; không coi bảng tính tay là kết quả hệ thống.

### 15.3. Cách viết kết luận

Một kết luận đủ bằng chứng có thể theo mẫu:

> Lời hứa hiện hành của invoice đã chuyển từ ngày 18 sang 24, giữ nguyên 30 triệu. Dữ liệu dự báo trong phạm vi và view đã ghi nhận phản ánh ngày mới, không cộng thêm ngày cũ. Invoice còn mở và due date vẫn là 15. Chưa có actual từ thao tác đổi ngày. Theo lịch giả định, tiền dự kiến còn 15 triệu trong các ngày 20–23, thấp hơn ngưỡng 20 triệu một khoản 5 triệu.

Chỉ dùng mẫu sau khi đã điền quan sát và bằng chứng. Nếu forecast vẫn theo ngày cũ, kết luận đúng là nguồn đã đổi nhưng tác động dự báo chưa được xác minh/hoàn tất, kèm lớp cần điều tra.

Tiêu chí cuối cùng là nối được câu chuyện kinh tế với dữ liệu: khách vẫn nợ cùng khoản tiền, chỉ thay kỳ vọng thời điểm trả; hệ thống dự báo cần phản ánh đúng thời điểm đó trong đường hỗ trợ, còn công nợ và tiền thực tế phải giữ đúng bản chất của chúng.

# Thiết lập hoặc kiểm tra exchange rate type, tỷ giá và ngày quy đổi

## 1. Mục tiêu và tình huống nghiệp vụ

Trong chương **Thuế và ngoại tệ**, một chứng từ có đồng tiền giao dịch khác đồng tiền kế toán phải được **quy đổi bằng đúng loại tỷ giá, cặp tiền tệ và ngày tham chiếu**. Sai lệch một trong ba yếu tố có thể làm sai giá trị phải thu/phải trả, thuế, giá trị hàng hóa hoặc khoản chênh lệch tỷ giá khi thanh toán. Hệ thống vẫn có thể cho ghi sổ thành công dù kết quả khác chính sách nghiệp vụ.

Bài học thuộc phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, mua hàng, bán hàng và logistics trên SAP; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định nguyên nhân. Người học cần:

1. Hiểu **exchange rate type**, **exchange rate**, **translation ratio**, **quotation direction** và **translation date**.
2. Biết nơi kiểm tra cấu hình và dữ liệu tỷ giá trong SAP ERP/SAP S/4HANA, phân biệt dữ liệu đã bảo trì với tỷ giá thực sự được áp dụng.
3. Xác định sự khác nhau giữa **document date**, **posting date**, **translation date**, **tax date** và **clearing/payment date**.
4. Tính được số tiền quy đổi, giải thích chứng từ FI có ngoại tệ và đối chiếu chênh lệch tỷ giá khi thanh toán hoặc đánh giá cuối kỳ.
5. Thiết kế ca kiểm thử cho tỷ giá thiếu, sai chiều, sai yếu tố quy đổi, sai ngày, sai loại, làm tròn và các ngoại lệ tích hợp MM/SD/FI.

**Giới hạn áp dụng:** Tên giao dịch, thứ tự ưu tiên nguồn tỷ giá, khả năng sửa tỷ giá trên chứng từ, số đồng tiền song song và cách xử lý chênh lệch phụ thuộc **phiên bản SAP, company code, document type, nghiệp vụ, cấu hình, country localization và tích hợp**. Toàn bộ mã dữ liệu, tỷ giá và thuế suất trong ví dụ là **giả định đào tạo**, không đại diện tỷ giá ngân hàng thực tế hoặc quy định thuế của quốc gia nào.

## 2. Năm khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ kiểm tra | Dễ nhầm với |
|---|---|---|---|
| **Exchange rate type** | Mã phân loại tỷ giá dùng theo chính sách/nghiệp vụ | Loại M trong một số hệ thống dùng cho tỷ giá trung bình; loại riêng cho nghiệp vụ mua/bán/đánh giá | Tỷ giá số cụ thể |
| **Exchange rate** | Giá trị chuyển đổi giữa hai đồng tiền tại mốc có hiệu lực | 1 USD = 25.000 VND tại mốc ví dụ | Số tiền VND đã ghi trên chứng từ |
| **Translation ratio/factor** | Tỷ lệ đơn vị đầu vào/đầu ra dùng để diễn giải con số tỷ giá | 100 USD đổi 2.500.000 VND cũng biểu thị 25.000 VND/USD | Tỷ lệ thuế hoặc phần trăm |
| **Quotation direction** | Cách yết giá trực tiếp/gián tiếp giữa hai đồng tiền | USD → VND khác cách hiển thị VND → USD | Chọn giao dịch thu/chi |
| **Translation date** | Ngày được nghiệp vụ dùng để **lấy tỷ giá** | Ngày 15/12/2026 lấy dòng có hiệu lực không muộn hơn ngày đó trong quy tắc minh họa | Document date, posting date, tax reporting date |

Một exchange rate type **không tự tạo ra tỷ giá**. Một dòng tỷ giá trong dữ liệu chủ **không chứng minh hệ thống đã sử dụng nó**: chứng từ có thể chỉ định tỷ giá thủ công, theo nguồn giao dịch (ví dụ PO), dùng tỷ giá quy đổi qua đồng tiền tham chiếu hoặc được xử lý bằng quy tắc khác.

### 2.1. Các đồng tiền của chứng từ

| Đồng tiền | Câu hỏi | Nơi cần đối chiếu |
|---|---|---|
| **Document/transaction currency** | Hóa đơn, đơn hàng, khoản công nợ gốc được ghi bằng đồng gì? | Header và các dòng chứng từ SD/MM/FI |
| **Local/company code currency** | Đơn vị hạch toán ghi sổ chính bằng đồng gì? | Company code, FI document, sổ cái |
| **Group/parallel currency** | Có cần báo cáo hợp nhất hoặc valuation view theo đồng tiền khác? | Cấu hình ledger/currency, FI/Universal Journal và tỷ giá chuyển đổi tương ứng |
| **Payment/settlement currency** | Ngân hàng thực trả/thu bằng đồng nào? | Payment document, bank clearing, exchange-rate differences |
| **Tax/reporting currency** | Báo cáo thuế hoặc cơ quan quản lý yêu cầu dùng đồng tiền và ngày tính nào? | Country-specific tax configuration, tax reporting, báo cáo thuế |

Không giả định **mọi đồng tiền phụ** dùng cùng exchange rate type và ngày; mỗi currency type hoặc valuation context có thể có logic riêng.

## 3. Mô hình xác định tỷ giá

Hệ thống cần xác định một tập đầu vào tương ứng:

~~~text
Business transaction
  + Company code / ledger / relevant currency type
  + Source currency and target currency
  + Exchange rate type used for that business process
  + Translation date / effective date
  + Quotation direction and translation ratio
  + Optional manual/PO/reference-currency determination
  ------------------------------------------------------
  = Applied conversion rate and translated amount
~~~

Quy trình chức năng:

~~~mermaid
flowchart TD
    A[Chứng từ phát sinh bằng ngoại tệ] --> B[Xác định đồng tiền nguồn và đích]
    B --> C[Xác định exchange rate type theo nghiệp vụ]
    C --> D[Xác định translation date thực tế]
    D --> E[Tìm tỷ giá hợp lệ và tỷ lệ quy đổi]
    E --> F{Có tỷ giá phù hợp?}
    F -->|Không| X[Kiểm tra tỷ giá, factor, chiều yết và nguồn thay thế]
    F -->|Có| G[Quy đổi, làm tròn theo đồng tiền và cấu hình]
    G --> H[Kiểm tra tỷ giá/tổng tiền trên chứng từ]
    H --> I[Hạch toán FI và các đồng tiền song song nếu có]
    I --> J[Thanh toán hoặc đánh giá lại công nợ theo ngày khác]
    J --> K[Đối chiếu tỷ giá áp dụng và bút toán chênh lệch]
~~~

Đây là **sơ đồ phân tích chức năng**, không phải thứ tự thuật toán bất biến của mọi sản phẩm SAP. Đặc biệt, SD pricing, MM invoice verification, Treasury và FI posting có thể khác nhau về nguồn tỷ giá.

## 4. Thiết lập và kiểm tra exchange rate type

### 4.1. Exchange rate type giải quyết việc gì?

Doanh nghiệp có thể cần nhiều chính sách tỷ giá: tỷ giá kế toán thường dùng, tỷ giá ngân hàng mua/bán, tỷ giá kế hoạch, tỷ giá đánh giá cuối kỳ hoặc loại đặc biệt theo nghiệp vụ. **Exchange rate type** định danh chính sách đó để xác định dòng tỷ giá tương ứng.

Trong nhiều hệ thống SAP, **M** thường là exchange rate type chuẩn dùng cho tỷ giá trung bình; các mã khác có thể tồn tại. **Không tự kết luận** rằng một mã B, G hoặc mã doanh nghiệp tự tạo luôn có cùng định nghĩa trong mọi hệ thống. Phải đọc **mô tả và cấu hình thực tế**.

Ở SAP GUI on-premise, chức năng cấu hình thường gặp:

- **OB07 – Check/Define Exchange Rate Types:** kiểm tra mã loại tỷ giá, các thuộc tính và khả năng áp dụng reference currency hoặc quy tắc liên quan nếu có.
- **OB08 – Enter Exchange Rates:** bảo trì các giá trị tỷ giá theo loại tỷ giá, cặp tiền tệ và ngày bắt đầu hiệu lực.
- **OBBS – Define Translation Ratios for Currency Translation:** kiểm tra tỷ lệ quy đổi giữa cặp tiền tệ theo loại tỷ giá.
- **Cấu hình đồng tiền của company code/ledger:** kiểm tra đồng tiền gốc và các đồng tiền bổ sung trong đường đi phù hợp với phiên bản.

Các tên/đường dẫn tùy phiên bản; SAP S/4HANA Cloud có thể dùng ứng dụng Fiori hoặc cơ chế nạp dữ liệu tỷ giá khác. **OB07 không thay thế OB08**: định nghĩa loại không đồng nghĩa đã có dòng tỷ giá cho ngày cần ghi sổ.

### 4.2. Checklist cấu hình exchange rate type

| Kiểm tra | Câu hỏi chức năng | Bằng chứng |
|---|---|---|
| Mã và mô tả | Có đúng loại tỷ giá đã được chính sách tài chính phê duyệt không? | Exchange rate type + mô tả trong customizing |
| Nghiệp vụ sử dụng | FI, MM, SD, Treasury hay đánh giá cuối kỳ đang dùng loại nào? | Thiết kế nghiệp vụ, cấu hình và thực tế chứng từ |
| Reference currency | Có sử dụng đồng tiền tham chiếu để tính qua cặp trung gian không? | Cấu hình và các tỷ giá nguồn đầy đủ |
| Alternative type / logic | Hệ thống có quy tắc chỉ định loại khác trong trường hợp riêng không? | Cấu hình áp dụng và trường nguồn trong chứng từ |
| Chiều tỷ giá | Có cho phép quy đổi trực tiếp/gián tiếp hoặc sử dụng tỷ giá đảo không? | Quy tắc quotation, dữ liệu bảo trì và phép tính thực |
| Phân quyền và thay đổi | Ai được sửa tỷ giá? Có log, approval và cơ chế nạp tự động không? | Quyền, lịch sử thay đổi, batch/interface job |

**Không giả định loại M luôn được chọn**: một ứng dụng có thể xác định tỷ giá từ điều kiện giá, PO, chứng từ liên quan, giao dịch thanh toán hoặc quy tắc do tổ chức quy định.

## 5. Bảo trì tỷ giá, cặp tiền tệ và translation ratio

### 5.1. Bộ dữ liệu đào tạo xuyên suốt

Giả định **company code C100**, đồng tiền nội tệ **VND**, nhà cung cấp **SUP-100**, đồng tiền giao dịch **USD**, tỷ giá loại **M** và quy tắc tìm dòng có hiệu lực gần nhất **không muộn hơn ngày quy đổi**. Không có tỷ giá thủ công, reference currency, tỷ giá cố định trên PO hoặc override nào khác.

| Loại | From → To | Có hiệu lực từ | Cách yết trong bài | Tỷ giá chuẩn hóa |
|---|---|---|---|---|
| M | USD → VND | **01/12/2026** | 1 USD = 25.000 VND | **25.000 VND/USD** |
| M | USD → VND | **16/12/2026** | 1 USD = 25.400 VND | **25.400 VND/USD** |
| M | USD → VND | **31/12/2026** | 1 USD = 25.600 VND | **25.600 VND/USD** |

Các ngày là **ngày hiệu lực** trong bài, không phải ngày người dùng nhập dòng dữ liệu. Với giả định nêu trên, ngày quy đổi **15/12** dùng 25.000; ngày **16/12** dùng 25.400; ngày **31/12** dùng 25.600. Không sử dụng ngày tương lai **16/12** cho chứng từ quy đổi theo **15/12** chỉ vì đó là dòng mới nhất khi xem màn hình.

### 5.2. Diễn giải translation ratio

Hai cách biểu diễn cùng giá trị:

~~~text
1 USD = 25.400 VND
100 USD = 2.540.000 VND
Rate per 1 USD = 2.540.000 / 100 = 25.400 VND
~~~

Nếu hệ thống dùng translation ratio **100 USD : 1 đơn vị lượng VND tương ứng theo cách nhập tỷ giá riêng**, con số trong ô tỷ giá có thể khác cách viết trực quan. Phải kiểm tra đúng **from-factor, to-factor và quotation** trước khi diễn giải giá trị nhập; không nhân thêm 100 lần chỉ vì nhìn thấy factor 100. Trong ví dụ này, chỉ dùng **tỷ giá chuẩn hóa 25.400 VND/USD** khi tính.

Trong SAP, translation factor/ratio giúp biểu diễn những cặp tiền có mệnh giá rất khác nhau và tuân theo cách lưu tỷ giá. Đừng coi con số *exchange rate* đứng riêng, chưa có **currency pair + quotation + factors**, là đủ để nhân với số tiền.

### 5.3. Direct quotation, indirect quotation và tỷ giá nghịch đảo

**Yết giá trực tiếp/gián tiếp** mô tả tỷ giá được phát biểu theo đồng tiền nào và từ góc nhìn nào. Quy đổi từ USD sang VND trong ví dụ:

~~~text
USD amount × 25.400 VND/USD = VND amount
1.000 USD × 25.400 = 25.400.000 VND
~~~

Phép nghịch đảo về mặt toán học:

~~~text
1 VND = (1 / 25.400) USD
25.400.000 VND / 25.400 = 1.000 USD
~~~

Tuy nhiên, **không mặc định ngân hàng mua và bán ngoại tệ là hai tỷ giá nghịch đảo chính xác**. Cặp tỷ giá chiều ngược lại có thể được bảo trì độc lập hoặc có spread; khả năng SAP tự tính nghịch đảo phụ thuộc cấu hình. Ngoài ra, không dùng cách hiểu về dấu biểu diễn tỷ giá trong một UI làm kết luận cho mọi phiên bản: cần xem định nghĩa quotation của hệ thống.

### 5.4. Cross rate qua đồng tiền tham chiếu

Nếu hệ thống dùng một đồng tiền tham chiếu, có thể xác định tỷ giá chéo từ hai tỷ giá trung gian, theo **cùng loại và ngày** đã quy định. Ví dụ toán học giả định:

~~~text
1 EUR = 1,10 USD
1 USD = 25.000 VND
=> 1 EUR = 1,10 × 25.000 = 27.500 VND
~~~

Đây chỉ là ví dụ **số học tỷ giá chéo**. Khi SAP trả về tỷ giá khác, kiểm tra reference currency, thứ tự các cặp, factors, direct/indirect quotation, làm tròn và nguồn tỷ giá ưu tiên; không ép kết quả theo phép nhân nếu cấu hình không sử dụng cách xác định này.

## 6. Ngày quy đổi: ngày nào thực sự quyết định tỷ giá?

### 6.1. Các ngày xuất hiện trên chứng từ

| Ngày | Ý nghĩa | Có tự động là ngày lấy tỷ giá không? |
|---|---|---|
| **Document date** | Ngày trên hóa đơn/chứng từ nguồn | **Không mặc nhiên.** Có thể dùng theo chính sách nghiệp vụ nhưng cần kiểm tra cấu hình. |
| **Posting date** | Ngày chứng từ hạch toán vào kỳ FI | Trong nhiều nghiệp vụ FI là nguồn mặc định của ngày quy đổi nếu không chỉ định ngày khác, nhưng **phải xác minh trên chứng từ thực**. |
| **Translation date / exchange rate date** | Ngày dùng để chọn tỷ giá | **Đúng về khái niệm**; có thể được người dùng nhập hoặc hệ thống xác định. |
| **Entry/creation date** | Ngày người dùng tạo chứng từ trên hệ thống | Thường khác posting date; không tự dùng làm translation date. |
| **Tax reporting/tax determination date** | Mốc phục vụ xác định/báo cáo thuế theo địa phương | Không được tự đồng nhất với ngày chuyển đổi FI; tùy quy định và localization. |
| **Payment/clearing date** | Mốc thanh toán/xóa công nợ | Có thể dùng tỷ giá khác thời điểm ghi nhận hóa đơn và sinh chênh lệch tỷ giá. |
| **Valuation key date** | Ngày đánh giá lại số dư ngoại tệ còn mở cuối kỳ | Khác ngày ghi hóa đơn; phục vụ đánh giá lại chứ không thay lịch sử giá trị ghi sổ gốc. |

**Một hóa đơn có thể có nhiều ngày khác nhau:** lập ngày 14/12, ghi sổ ngày 16/12, translation date ngày 15/12 và thanh toán ngày 20/12. Nếu người triển khai chỉ đọc **document date 14/12** để dự đoán tỷ giá, rất dễ trả lời sai.

### 6.2. Case ranh giới ngày hiệu lực

Với bảng tỷ giá mục 5 và giả định không override:

| Translation date thực tế | Dòng tỷ giá hợp lệ theo quy tắc minh họa | USD 1.000 quy đổi |
|---|---|---:|
| **15/12/2026** | 01/12, 25.000 | **25.000.000 VND** |
| **16/12/2026** | 16/12, 25.400 | **25.400.000 VND** |
| **20/12/2026** | 16/12, 25.400 | **25.400.000 VND** |
| **30/12/2026** | 16/12, 25.400 | **25.400.000 VND** |
| **31/12/2026** | 31/12, 25.600 | **25.600.000 VND** |

Ngày **30/11/2026** trong bộ dữ liệu **không có dòng trước hoặc đúng ngày đó**. Khi kiểm thử phải xác minh cách SAP xử lý thiếu tỷ giá hoặc nguồn thay thế đã cấu hình; không tự lấy dòng **01/12** để quy đổi ngược thời gian.

### 6.3. Kiểm tra “ngày nào đã được hệ thống dùng” như thế nào?

1. Mở **chứng từ FI** hoặc chứng từ nguồn, ghi document date, posting date, translation date và exchange rate đã áp dụng (nếu được hiển thị).
2. Ghi đồng tiền chứng từ, đồng tiền nội tệ/currency type và **số tiền thực tế từng đồng tiền**.
3. Xác định **exchange rate type hoặc nguồn tỷ giá** trong nghiệp vụ đã tạo chứng từ: cấu hình loại, PO, giao diện hay tỷ giá nhập tay.
4. Kiểm tra dòng tỷ giá hiệu lực đúng ngày, direction và factors.
5. Nhân lại bằng tỷ giá chuẩn hóa rồi so với số tiền trên chứng từ; phân biệt sai tỷ giá với **quy tắc làm tròn/decimals**.
6. Nếu không khớp, kiểm tra tỷ giá thủ công, indirect quote, reference currency, parallel currency và lịch sử thay đổi/đảo chứng từ.

Không kết luận SAP “lấy sai OB08” chỉ từ việc ngày trên hóa đơn và ngày giao dịch ngân hàng khác nhau.

## 7. Quy trình kiểm chứng cấu hình và dữ liệu tỷ giá

### 7.1. Chuỗi kiểm tra của SAP Functional

| Bước | Đối tượng kiểm tra | Cần lưu bằng chứng |
|---|---|---|
| 1. Chính sách | Tỷ giá dùng cho FI/AP/AR, MM invoice, SD billing, Treasury và kỳ đánh giá | Tài liệu nghiệp vụ được phê duyệt và mục đích của rate type |
| 2. Đồng tiền | Company code currency, document currency, parallel currencies, conversion settings | Đơn vị tổ chức, currency type và ledger áp dụng |
| 3. Exchange rate type | Cấu hình loại tỷ giá, reference currency và các quy tắc liên quan | Mã rate type, thuộc tính, phạm vi nghiệp vụ |
| 4. Translation ratio | Cặp tiền và tỷ lệ, quotation, chiều ngược | From/To currency, from/to factor, hiệu lực |
| 5. Tỷ giá theo ngày | Dòng ngày hiệu lực cho đúng loại và cặp tiền | Rate valid-from, con số đã chuẩn hóa |
| 6. Nguồn ghi chứng từ | FI/PO/MIRO/SD hoặc interface, tỷ giá nhập tay/được cố định nếu có | Document flow, field value và nguồn dữ liệu |
| 7. Bút toán | Document currency amount, local/parallel currency amounts, tax lines | FI document, tài khoản, tiền tệ, tài liệu tham chiếu |
| 8. Thanh toán/đánh giá | Ngày thanh toán, tỷ giá clearing; valuation key date và reversals | Accounting documents, realized/unrealized FX gain/loss |
| 9. Đối chiếu | Công nợ, chứng từ và số dư FI/CO | Số tiền trước/sau, phương pháp tính, người kiểm tra |

Tại SAP GUI on-premise, **OB07**, **OB08**, **OBBS** là các điểm khởi đầu phổ biến; **FB03** thường dùng để xem chứng từ FI, **MIRO** cho logistics invoice verification và **F.05/FAGL_FCV** hoặc ứng dụng tương ứng có thể dùng trong quy trình foreign currency valuation tùy phiên bản. Các app Fiori và transaction cụ thể phải được xác nhận tại hệ thống dự án.

### 7.2. Thứ tự tìm lỗi khi thấy tỷ giá sai

~~~text
1. Source currency và target currency có đúng?
2. Company code / ledger / currency type có đúng?
3. Rate type hoặc nguồn rate trên nghiệp vụ có đúng?
4. Translation date hệ thống dùng là ngày nào?
5. Có dòng tỷ giá có hiệu lực tại ngày đó không?
6. Factors và quotation/chiều tỷ giá có đúng?
7. Có tỷ giá thủ công, tỷ giá cố định trên chứng từ nguồn,
   reference currency hoặc alternate determination không?
8. Currency decimal places và rounding có đúng?
9. Chứng từ đã được ghi sổ chưa? Có reversal/reposting?
10. Giá trị chứng từ gốc, thuế, clearing và đánh giá cuối kỳ
    được đối chiếu ở cùng transaction/currency type/period chưa?
~~~

Đừng sửa ngay dữ liệu tỷ giá toàn hệ thống khi một chứng từ lẻ bị sai. Một thay đổi tỷ giá hiệu lực quá rộng có thể ảnh hưởng **nhiều chứng từ sắp hạch toán**; phải xác định lỗi ở dữ liệu chủ, điều kiện ngày, chứng từ nguồn hay thao tác thủ công trước.

## 8. Ví dụ xuyên suốt: hóa đơn mua hàng ngoại tệ có thuế

### 8.1. Giả định tính toán

Company code **C100**, đồng tiền nội tệ **VND**; nhà cung cấp **SUP-100** gửi hóa đơn **USD**. Giả định:

- Hóa đơn ghi nhận **15/12/2026**, translation date thực tế **15/12/2026**.
- Exchange rate type **M**, cặp USD → VND và tỷ giá **25.000 VND/USD** theo mục 5.
- Giá trị mua hàng/chi phí trước thuế **1.000 USD**, thuế đầu vào **10% = 100 USD**, tổng phải trả **1.100 USD**.
- Trong **ví dụ đào tạo**, thuế đầu vào được xem là **được khấu trừ**, thuế tính theo tỷ lệ 10% trên giá trị trước thuế, cùng tỷ giá với hóa đơn, không có chi phí khác, không có xử lý tax-date/rate riêng, không có rounding discrepancy.
- Tài khoản minh họa **Chi phí mua hàng**, **Thuế GTGT đầu vào** và **Phải trả nhà cung cấp** là nhãn nghiệp vụ, không phải số tài khoản SAP cụ thể.

**Chú ý thuế:** Mức 10%, điều kiện khấu trừ và cách quy đổi khoản thuế hoàn toàn là **giả định để học phép tính**; trong triển khai thật phải dùng **tax code, country localization, tax reporting date, quy tắc làm tròn và pháp luật áp dụng**. Không thay tax code chỉ để ép kết quả VND theo một phép nhân.

### 8.2. Tính và đối chiếu bút toán ngày ghi hóa đơn

| Thành phần | USD | Tỷ giá | Giá trị nội tệ |
|---|---:|---:|---:|
| Giá trị trước thuế | 1.000 | 25.000 VND/USD | **25.000.000 VND** |
| Thuế đầu vào giả định 10% | 100 | 25.000 VND/USD | **2.500.000 VND** |
| **Phải trả nhà cung cấp** | **1.100** | 25.000 VND/USD | **27.500.000 VND** |

~~~text
1.000 USD × 25.000 VND/USD = 25.000.000 VND
100 USD × 25.000 VND/USD   =  2.500.000 VND
1.100 USD × 25.000 VND/USD = 27.500.000 VND

Tổng Nợ minh họa = 25.000.000 + 2.500.000 = 27.500.000 VND
Tổng Có minh họa = 27.500.000 VND
~~~

Với mô hình **expense invoice** giả định và các tài khoản được cấu hình tương ứng, diễn giải kinh tế của chứng từ FI có thể là:

| Nhãn tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí mua hàng | 25.000.000 | 0 |
| Thuế đầu vào đủ điều kiện khấu trừ | 2.500.000 | 0 |
| Phải trả nhà cung cấp | 0 | 27.500.000 |
| **Tổng** | **27.500.000** | **27.500.000** |

Đây là **minh họa cấu trúc số học**. Với **stock material được định giá**, khoản trước thuế có thể đi vào tồn kho, GR/IR hoặc price difference tùy quy trình PO–GR–IR và price control, chứ không nhất thiết là chi phí mua hàng. Không sao chép bảng tài khoản này thành mẫu posting cho tất cả chứng từ MIRO.

### 8.3. Thanh toán ngày 20/12/2026

Giả định khoản phải trả **1.100 USD** được thanh toán toàn bộ ngày **20/12/2026**, tỷ giá dùng để ghi **thanh toán/clearing** theo chính sách là **25.400 VND/USD**, ngân hàng xuất đúng **1.100 USD**, không có phí ngân hàng và không có đánh giá ngoại tệ giữa chừng.

~~~text
Giá trị khoản phải trả ghi hóa đơn = 1.100 × 25.000
                                  = 27.500.000 VND
Giá trị thanh toán theo tỷ giá mới = 1.100 × 25.400
                                  = 27.940.000 VND
Chênh lệch = 27.940.000 - 27.500.000
           = 440.000 VND
~~~

Với **khoản phải trả USD**, VND mất giá (từ 25.000 lên 25.400 VND/USD) làm số VND cần chi tăng. Theo giả định, **440.000 VND là lỗ tỷ giá đã thực hiện** khi tất toán khoản phải trả. Diễn giải bút toán kinh tế:

| Nhãn tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả nhà cung cấp | 27.500.000 | 0 |
| Lỗ tỷ giá khi thanh toán | 440.000 | 0 |
| Tiền gửi ngân hàng | 0 | 27.940.000 |
| **Tổng** | **27.940.000** | **27.940.000** |

Bút toán FI thực tế có thể được tách thành nhiều document và account tùy **payment program, bank clearing, valuation settings và cách chuyển đổi tài khoản**. Chỉ kết luận từ **document flow và posting thực**.

**Đảo chiều kinh tế với khoản phải thu:** nếu một khoản phải thu USD được ghi với tỷ giá 25.000 và thu đủ USD khi tỷ giá tăng lên 25.400 VND/USD, phần tăng giá trị VND thường là **lãi tỷ giá thực hiện** theo giả định cơ bản. Không dùng cùng dấu lỗ/lãi cho phải thu và phải trả.

### 8.4. Đánh giá cuối kỳ khi chưa thanh toán

Đây là **một tình huống khác, độc lập** với phần thanh toán ngày 20/12: giả sử khoản phải trả **1.100 USD** vẫn mở tại **31/12/2026**, tỷ giá đánh giá cuối kỳ được chính sách lựa chọn cũng là **25.600 VND/USD** (ở đây giả định cùng số với loại M nhưng quy trình valuation có thể dùng loại khác).

~~~text
Book amount before valuation = 1.100 × 25.000 = 27.500.000 VND
Valuation amount at 31/12    = 1.100 × 25.600 = 28.160.000 VND
Unrealized FX loss           =    660.000 VND
~~~

Khoản **660.000 VND** là **chênh lệch đánh giá chưa thực hiện** trong mô hình minh họa; nó **không cộng dồn** với lỗ đã thực hiện 440.000 của nhánh thanh toán, vì đây là **hai kịch bản độc lập**. Khi chứng từ được thanh toán ở kỳ sau, hệ thống có thể đảo hoặc xử lý lại bút toán valuation theo thiết kế. Phải truy các accounting documents để tránh cộng hai lần một biến động kinh tế.

## 9. Phân biệt tỷ giá kế toán, tỷ giá thuế và tỷ giá trên chứng từ logistics

### 9.1. Vì sao cùng một số USD có nhiều giá trị VND?

Một giao dịch có thể xuất hiện các số tiền VND khác nhau do:

| Nguồn | Điều kiện có thể khác | Nơi kiểm tra |
|---|---|---|
| **FI posting** | Translation date, exchange rate type, tỷ giá thủ công, các currency type | FI header và line items, currency amounts |
| **SD sales order / billing** | Pricing date, currency conversion cho điều kiện giá, billing date, nguồn tỷ giá của billing | Pricing conditions, billing document, accounting interface |
| **MM purchase order** | Currency/rate được xác định ở PO và khả năng **fixed exchange rate** theo chính sách | PO header, exchange-rate field, fixed indicator nếu có |
| **MM goods receipt / invoice verification** | Ngày ghi sổ, PO exchange rate, điều kiện xác định giá và chênh lệch GR/IR | PO, material document, MIRO document, FI |
| **Tax calculation/reporting** | Tax code, tax date, nơi phát sinh nghĩa vụ thuế, quy định địa phương và rounding | Tax lines, tax base, tax reporting và localization |
| **Bank/treasury settlement** | Tỷ giá giao dịch ngân hàng hoặc tỷ giá giao dịch được xác định riêng | Bank document, payment/clearing records |
| **Foreign currency valuation** | Valuation date, valuation method, loại tỷ giá và currency/ledger | Valuation run, posting và reversal |

**Không đồng nhất tax date với translation date của FI.** Một nghiệp vụ có thể sử dụng ngày tính thuế khác ngày quy đổi kế toán tùy quốc gia và thiết kế. Để kiểm tra, ghi cùng lúc **tax base**, **tax amount** ở document currency/local currency và ngày/tỷ giá nguồn của từng thành phần.

### 9.2. Ví dụ chênh giá trên chuỗi PO–GR–IR

Giả sử PO bằng USD được tạo khi tỷ giá 25.000, goods receipt diễn ra khi tỷ giá 25.400 và invoice receipt diễn ra khi tỷ giá 25.600. Đừng nhân ba số rồi lập tức quy “sai tỷ giá”:

1. PO có **tỷ giá cố định** hay cho phép xác định lại?
2. Goods receipt là **valuated GR** hay non-valuated GR? Vật tư dùng **standard price hay moving average price**?
3. Invoice verification lấy tỷ giá PO, tỷ giá theo ngày hay tỷ giá khác theo thiết kế?
4. Có chênh lệch **GR/IR**, **price difference**, **exchange difference** hoặc điều chỉnh tồn kho theo valuation không?
5. FI ghi cùng **posting period và currency type** với dữ liệu MM đang so không?

Chỉ khi biết những đầu vào đó mới kết luận số tiền nào đúng và tài khoản nào phải nhận chênh lệch.

### 9.3. Bảng kiểm riêng cho thuế

| Hạng mục | Câu hỏi kiểm chứng |
|---|---|
| Thuế suất và tax code | Có đúng loại thuế, mức thuế, điều kiện khấu trừ, ngày hiệu lực của quy định không? |
| Tax base | Có bao gồm đúng hàng hóa/dịch vụ, phí vận chuyển, chiết khấu và phụ phí theo luật không? |
| Tax date | Ngày dùng cho thuế được xác định theo chính sách và localization nào? |
| Đồng tiền thuế | Tax amount được ghi ở document currency, local currency hay reporting currency? |
| Quy đổi | Nếu cần quy đổi thuế, tỷ giá và ngày có đúng quy định địa phương không? |
| Rounding | Làm tròn theo dòng, theo tax code, theo chứng từ hay theo tổng; currency decimals nào được áp dụng? |
| FI posting | Tax line và tax account có khớp tax base/tax reporting không? |

Lỗi thuế có thể do **tax determination** hoặc **rounding**, dù tỷ giá của phần công nợ hoàn toàn đúng. Không thay đổi exchange rate type để sửa một tax code bị sai.

## 10. Quy tắc làm tròn, currency decimals và giá trị so sánh

SAP quản lý chữ số thập phân của đồng tiền và có thể dùng currency-specific decimal settings; chứng từ có thể làm tròn tại các bước khác nhau. Trong bài học, giả định **đơn vị hiển thị VND không có phần thập phân** và phép tính đều ra số nguyên để đơn giản hóa.

Khi xuất hiện vài đồng hoặc vài cent chênh lệch, cần phân biệt:

1. Tỷ giá nhập có được **nhân với factor** trước hay sau khi làm tròn?
2. Đơn vị từ currency source/target có bao nhiêu decimal places theo hệ thống?
3. Hệ thống làm tròn **mỗi line item** hay **tổng tài liệu**?
4. Thuế được tính trên **base bằng USD** rồi quy đổi hay tính từ **base VND** đã làm tròn?
5. Có **exchange rate được lưu với độ chính xác cao hơn số hiển thị** không?
6. Có parallel currencies hoặc valuation views làm phát sinh số tiền nội tệ phụ không?

Ví dụ minh họa cho cách làm tròn **khác điểm xử lý**:

~~~text
Ba dòng, mỗi dòng quy đổi ra 33,335 VND (số giả định).
Nếu làm tròn từng dòng đến 2 decimals:
  33,34 + 33,34 + 33,34 = 100,02
Nếu cộng giá trị chưa làm tròn rồi làm tròn:
  33,335 × 3 = 100,005 -> 100,01 theo một quy tắc làm tròn đã chọn
~~~

Ví dụ cho thấy **thứ tự làm tròn** có thể làm kết quả khác nhau, không phải xác nhận SAP thực hiện kiểu nào cho tất cả đồng tiền. Người triển khai phải dựa vào currency configuration, calculation trace và accounting document.

## 11. Các lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Khả năng gây lỗi | Kiểm tra đầu tiên |
|---|---|---|
| “Exchange rate missing” khi ghi chứng từ | Thiếu rate type/currency pair/ngày hiệu lực, sai quotation/factor hoặc không có source rate hợp lệ | Type, From/To currency, translation date, dữ liệu OB08 và ratio |
| Chứng từ 15/12 dùng tỷ giá 16/12 | Nhầm translation date, nhập thủ công, nguồn tỷ giá khác, logic chọn ngày bị hiểu sai | Trường ngày quy đổi và exchange rate trên chứng từ; source determination |
| Tỷ giá nhân sai 100/1.000 lần | Sai translation ratio, unit factor hoặc UoM hiểu nhầm | From/to factor, direction, giá trị chuẩn hóa |
| Chứng từ dùng rate type khác M | Thiết kế đặc thù, cấu hình nghiệp vụ, manual rate hoặc nguồn PO | Chứng từ nguồn, rate type và quy tắc ứng dụng |
| Tỷ giá ngược chiều cho kết quả lạ | Reverse quotation, direct/indirect quotation, thiếu cặp chiều ngược hoặc spread | Currency pair, chiều quotation, inverse config |
| FI value khác phép tính từ PO | Fixed PO rate, pricing date khác, GR/IR, standard price, price difference | PO exchange-rate field, GR/IR, posting data và valuation |
| AP clearing tạo lỗ/lãi ngoài dự kiến | Tỷ giá payment/clearing khác ngày invoice hoặc có valuation trước đó | Original open item, payment, clearing, FX accounts, valuation reversal |
| Tỷ giá đúng nhưng thuế VND lệch | Tax code, tax date, tax base hoặc rounding khác chính sách | Tax lines, tax determination, local regulation |
| Document currency đúng, group currency sai | Currency type/ledger rate determination và rounding khác | Company code/ledger settings, parallel currency amounts |
| Báo cáo cuối kỳ khác số dư trước valuation | Valuation posting, reversal, FX difference accounts, kỳ/ledger | Valuation run, posting date, accounting documents |
| Một chứng từ ngoại tệ bị sai, chứng từ khác đúng | Manual override hoặc nguồn tạo chứng từ khác | Header exchange rate, user input, interface payload, document flow |

**Ưu tiên phân tích:** **document currency và target currency → rate type → translation date → rate validity → quotation/factor → manual/source determination → rounding → FI accounting → tax/clearing/valuation**. Không bắt đầu bằng cách sửa OB08 khi chưa chứng minh dòng tỷ giá là nguyên nhân.

## 12. Bộ kiểm thử tích hợp chức năng

Các ca dưới đây dùng **bộ dữ liệu ở mục 5 và mục 8**, trừ khi có ghi rõ thay đổi. Hãy ghi bản cấu hình SAP thực tế, tài khoản, người nhập, ngày và tiền tệ để đối chiếu kỳ vọng với kết quả.

| Test ID | Kích hoạt | Kỳ vọng theo giả định của bài |
|---|---|---|
| **TC01** | USD 1.000, translation date 15/12/2026 | Lấy M USD→VND tại 01/12, quy đổi **25.000.000 VND** |
| **TC02** | USD 1.000, translation date 16/12/2026 | Lấy M USD→VND tại 16/12, quy đổi **25.400.000 VND** |
| **TC03** | USD 1.000, translation date 20/12/2026 | Theo giả định as-of, vẫn dùng **25.400.000 VND** |
| **TC04** | USD 1.000, translation date 31/12/2026 | Dùng tỷ giá 25.600, quy đổi **25.600.000 VND** |
| **TC05** | Translation date 30/11/2026, không có dòng trước đó | Phát hiện **thiếu nguồn rate**, kiểm tra thông báo hoặc fallback nếu cấu hình; không tự lấy tỷ giá ngày 01/12 |
| **TC06** | Đổi rate type từ M sang loại riêng chưa có USD→VND | Kiểm tra hành vi thiếu tỷ giá/nguồn thay thế; không mặc định M áp dụng cho mọi type |
| **TC07** | Currency pair đảo VND→USD | Kiểm tra chiều quotation và inverse-rate rule; kết quả phải tương ứng chính sách |
| **TC08** | Nhập translation ratio không tương thích | Phát hiện tỷ giá nhân sai hệ số; giải thích từ from/to factor |
| **TC09** | Document date 14/12, posting date 16/12, translation date 15/12 | Chứng minh được **ngày thực dùng 15/12**; không suy từ hai trường còn lại |
| **TC10** | Hóa đơn USD 1.000 + thuế USD 100 ngày 15/12 | Trước thuế 25m VND, thuế 2,5m, phải trả 27,5m theo giả định tax code/rate |
| **TC11** | Thanh toán 1.100 USD ngày 20/12, 25.400 | Cash out 27,94m VND; **lỗ tỷ giá thực hiện 440.000 VND** trong mô hình cơ bản |
| **TC12** | Giữ khoản phải trả 1.100 USD đến 31/12, rate 25.600 | Giá trị đánh giá 28,16m; lỗ tỷ giá chưa thực hiện 660.000 nếu valuation dùng rate đó |
| **TC13** | Hóa đơn có tỷ giá nhập tay khác với OB08 | Phát hiện nguồn thủ công/quyền override, không kết luận OB08 sai chỉ từ số chứng từ |
| **TC14** | PO có fixed exchange rate và MIRO ghi ngày khác | Chứng minh nguồn tỷ giá thực của MM và phân loại price/exchange difference theo cấu hình |
| **TC15** | Đổi company code/parallel currency configuration trên ca độc lập | Kiểm tra currency types, exchange rate determination và amount từng ledger |
| **TC16** | Tax reporting date khác translation date của FI | Ghi rõ chính sách/law/localization; đối chiếu tax base, tax amount, rounding |
| **TC17** | Ngày giao dịch có revaluation trước khi thanh toán | Đối chiếu valuation postings/reversals và realized FX, không cộng lỗ/lãi hai lần |
| **TC18** | Interface gửi tiền tệ nguồn/đích đảo chiều hoặc thiếu translation date | Ghi lỗi payload và trace mapping; không sửa rate master khi dữ liệu nguồn sai |

**Hướng kiểm thử:** có ít nhất một ca **đúng tại ngày biên**, một ca **không có tỷ giá**, một ca **rate thủ công** và một ca **tỷ giá dẫn tới chênh lệch FI**. Kết quả “hệ thống cho lưu” chưa chứng minh tỷ giá/thuế đã chính xác; cần đối chiếu **số tiền thực tế trên FI line items**.

### 12.1. Biểu mẫu bằng chứng cho mỗi test case

~~~text
Test ID:
Business process (FI/AP/AR, MM, SD, valuation...):
Company code / ledger / currency types:
Document number / source reference:
Document currency / target currency:
Document date / posting date / translation date / clearing date:
Exchange rate type / rate source:
From currency -> to currency / quotation:
Valid-from date / from-factor / to-factor / normalized rate:
Manual override / fixed rate / reference currency (if any):
Foreign currency amount:
Expected local / parallel currency amount:
Actual FI amount + tax base/tax amount (if applicable):
Valuation / clearing / FX difference documents:
Expected vs actual, variance and root cause:
PASS / FAIL / evidence screenshot or document trace:
~~~

## 13. Bài thực hành và tự đối chiếu

Sử dụng **duy nhất tỷ giá giả định** tại mục 5; coi ba trường hợp là **độc lập**, không cộng dồn công nợ hoặc chênh lệch giữa các trường hợp. Không có tỷ giá thủ công, tỷ giá PO cố định hoặc reference-currency override, trừ câu hỏi yêu cầu phân tích ngoại lệ.

### Đề bài A: hai chứng từ cùng ngày nhập, khác translation date

Kế toán nhập hai expense invoices cùng ngày thao tác **16/12/2026**, đều có **500 USD trước thuế** và không xét thuế:

1. **A1:** Translation date **15/12/2026**.
2. **A2:** Translation date **16/12/2026**.

Hãy xác định exchange rate type, tỷ giá có hiệu lực và số VND của từng chứng từ. Giải thích vì sao ngày người dùng nhập liệu giống nhau không có nghĩa tỷ giá phải giống nhau.

### Đề bài B: công nợ và thuế

Một hóa đơn mua **800 USD** trước thuế, thuế **10%** theo giả định của bài, translation date **20/12/2026**; toàn bộ tax base và thuế được quy đổi theo cùng tỷ giá M USD→VND. Hãy tính:

- Giá trị trước thuế bằng VND.
- Thuế bằng USD và VND.
- Tổng phải trả USD và VND.

Giả định khoản thuế được hạch toán theo cách minh họa ở mục 8 và bỏ qua các quy định khác.

### Đề bài C: thanh toán khoản phải trả

Một khoản phải trả **600 USD** được ghi ngày **15/12/2026** theo tỷ giá M của ngày đó. Khoản này được trả toàn bộ ngày **20/12/2026** theo tỷ giá M tương ứng, không có valuation trước, không có bank charge.

Hãy tính chênh lệch tỷ giá **đã thực hiện**, cho biết là lãi hay lỗ nếu company code đang ghi sổ VND.

### Đề bài D: phân tích lỗi nguồn tỷ giá

Một chứng từ AP có document date 15/12, posting date 16/12, translation date 15/12, 1.000 USD; hệ thống ghi 25.400.000 VND dù bộ dữ liệu cho rằng phải là 25.000.000 VND. Hãy nêu **ít nhất sáu kiểm tra cần làm** trước khi chỉnh OB08.

### Đáp án tự đối chiếu

| Câu | Kết quả | Lý do |
|---|---|---|
| **A1** | **M**, 25.000 VND/USD, **12.500.000 VND** | Translation date 15/12 dùng dòng hiệu lực 01/12 |
| **A2** | **M**, 25.400 VND/USD, **12.700.000 VND** | Translation date 16/12 dùng dòng hiệu lực 16/12 |
| **B – trước thuế** | **800 × 25.400 = 20.320.000 VND** | Ngày 20/12 dùng tỷ giá 16/12 |
| **B – thuế** | **80 USD = 2.032.000 VND** | Giả định thuế suất 10% và cùng tỷ giá |
| **B – tổng phải trả** | **880 USD = 22.352.000 VND** | 20.320.000 + 2.032.000 |
| **C – công nợ** | **600 × 25.000 = 15.000.000 VND** | Giá trị ban đầu |
| **C – thanh toán** | **600 × 25.400 = 15.240.000 VND** | Giá trị ngân hàng theo giả định |
| **C – chênh lệch** | **240.000 VND lỗ tỷ giá thực hiện** | Trả nhiều VND hơn để tất toán cùng số USD |

Với **D**, tối thiểu đối chiếu: (1) tỷ giá thực và loại tỷ giá trên FI document; (2) translation date được hệ thống sử dụng; (3) có manual exchange-rate override hay không; (4) cặp tiền đúng chiều và translation ratio; (5) nguồn tỷ giá từ PO/interface hoặc chính sách nghiệp vụ; (6) reference currency/alternate determination; (7) amount local/parallel currency và rounding; (8) có reversal/reposting không. Chỉ thay đổi dữ liệu tỷ giá khi đã xác định chính xác lỗi **nguồn master rate**.

## 14. Mẫu quy trình nghiệm thu cấu hình

| Câu hỏi nghiệm thu | Điều kiện đạt |
|---|---|
| Exchange rate type có đúng chính sách? | Có mô tả, owner và nghiệp vụ sử dụng được phê duyệt |
| Dữ liệu tỷ giá đã đủ? | Đúng type/pair, ngày hiệu lực, quotation, ratio; khoảng thiếu có xử lý rõ |
| Translation date được xác định đúng? | Có bằng chứng từ chứng từ với document/posting/tax date tách biệt |
| Tỷ giá chứng từ khớp mô hình? | Có phép tính và số liệu FI thực trên document/parallel currencies |
| Thuế có được đối chiếu riêng? | Tax code, base, rate/date, rounding và reporting được xác minh |
| MM/SD có dùng đúng nguồn? | Có chuỗi chứng từ và kiểm tra PO fixed-rate/pricing source khi áp dụng |
| Chênh lệch tỷ giá đúng bản chất? | Có phân biệt payable/receivable, realized/unrealized, clearing và valuation reversal |
| Các trường hợp âm tính đã kiểm thử? | Rate missing, reverse quotation, wrong factor, wrong date và manual override có chứng cứ |
| Quản trị thay đổi và tái kiểm chứng? | Có chủ sở hữu, lịch sử cập nhật tỷ giá, kiểm tra chứng từ sau thay đổi |

## 15. Ghi nhớ cho SAP Functional

- **Exchange rate type** xác định **loại tỷ giá**; **OB08 hoặc nguồn rate khác** cung cấp số tỷ giá; **translation date** quyết định **dòng nào có hiệu lực**; **quotation/factor** quyết định **cách diễn giải con số**.
- **Document date, posting date, translation date, tax date, clearing date và valuation date** có vai trò khác nhau; chỉ lấy đúng ngày mà nghiệp vụ dùng để quy đổi.
- **Đúng tỷ giá trên master data chưa đủ**: kiểm tra tỷ giá thực, số tiền transaction/local/parallel currency và nguồn determination trên **chứng từ FI**.
- **Thuế, GR/IR, giá tồn kho, công nợ, tỷ giá thanh toán và định giá cuối kỳ** có thể có quy tắc riêng; cần truy document flow xuyên FI–MM–SD và đối chiếu đúng đồng tiền/kỳ.
- Khoản chênh lệch giữa **ghi nhận công nợ và thanh toán** là chênh lệch **đã thực hiện** trong ví dụ; chênh lệch **đánh giá khoản còn mở cuối kỳ** là nhánh **chưa thực hiện**. Không cộng hai kịch bản độc lập.
- Chỉ sửa cấu hình hoặc tỷ giá sau khi có **khóa đối chiếu, phép tính, chứng từ và nguyên nhân được xác minh**; luôn kiểm thử lại các ngày hiệu lực và chứng từ liên quan.

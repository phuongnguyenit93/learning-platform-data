# Thiết lập fiscal year variant và posting period theo nhu cầu hạch toán

## Mục tiêu bài học

Trong SAP Financial Accounting, cấu trúc năm tài chính và quyền hạch toán theo kỳ giải quyết hai câu hỏi khác nhau: một ngày thuộc năm/kỳ nào, và người dùng có được ghi sổ vào kỳ đó hay không. Thiết lập đúng cần đáp ứng lịch kế toán, kế hoạch khóa sổ và các luồng tích hợp từ mua hàng, bán hàng, sản xuất, logistics và kiểm soát chi phí.

Sau bài học này, bạn có thể:

- Phân biệt fiscal year variant với posting period variant.
- Ánh xạ ngày hạch toán vào năm tài chính và kỳ, gồm trường hợp năm không trùng năm dương lịch.
- Thiết kế phạm vi mở kỳ theo loại tài khoản và nhu cầu điều chỉnh.
- Kiểm tra kỳ đặc biệt, quyền người dùng và các lớp kiểm soát FI, CO, MM liên quan.
- Xây dựng ca kiểm thử để chứng minh kỳ đúng được phép và kỳ ngoài phạm vi bị chặn.

Các ví dụ dùng dữ liệu minh họa độc lập. Không có thay đổi cấu hình hoặc bút toán SAP thực tế nào được thực hiện trong bài. Phần hướng dẫn phân biệt môi trường Public Edition với các cách cấu hình S/4HANA khác; cần dùng đúng hướng dẫn của edition và release đang triển khai.

## 1. Hai quyết định phải tách riêng

| Câu hỏi | Đối tượng chính | Ví dụ |
|---|---|---|
| Ngày này thuộc năm tài chính và kỳ nào? | Fiscal year variant, viết tắt FYV | 15/02/2027 thuộc kỳ 11 năm tài chính 2026 theo lịch bắt đầu tháng 4 |
| Kỳ đó hiện có được phép hạch toán không? | Posting period variant, viết tắt PPV, cùng các điều kiện quyền | Kỳ 11 chỉ mở cho người thực hiện điều chỉnh được phân công |
| Có được ghi nhận vào một kỳ đặc biệt không? | FYV có kỳ đặc biệt, điều khiển mở kỳ và thao tác nhập kỳ phù hợp | Ngày thuộc kỳ cuối năm được ghi riêng vào kỳ 13 |
| Một giao dịch tích hợp có vượt các kiểm tra liên quan không? | Kiểm soát FI và các lớp kiểm soát của quy trình | FI mở nhưng giao dịch vẫn bị chặn bởi kỳ hoặc nghiệp vụ CO/MM |

FYV xác định lịch và số kỳ, không tự quyết định kỳ đang mở hay đóng. PPV quản lý phạm vi được hạch toán và có thể được gán cho nhiều company code. Hai công ty dùng chung PPV sẽ chịu tác động chung khi mở/đóng kỳ của variant đó. [SAP Learning – Defining Posting Periods in Financial Accounting](https://learning.sap.com/courses/customizing-financial-document-control/defining-posting-periods-in-financial-accounting).

Có thể ghi nhớ chuỗi kiểm tra:

**Posting date → năm/kỳ theo FYV → PPV áp dụng → loại tài khoản/phạm vi tài khoản → quyền và các điều kiện nghiệp vụ khác.**

Đây là khung phân tích. Thứ tự thông báo thực tế có thể khác theo ứng dụng và nghiệp vụ; không dùng một thông báo đầu tiên để bỏ qua các kiểm tra còn lại.

### 1.1. Vì sao nhầm hai loại variant gây hậu quả?

Nếu doanh nghiệp cần hạch toán vào tháng 11 nhưng PPV đang đóng tháng 11, không đổi FYV để làm ngày đó rơi vào một kỳ khác. FYV là lịch tài chính, không phải công cụ né kiểm soát khóa sổ.

Ngược lại, mở thêm kỳ không sửa được một FYV làm ngày tháng bị ánh xạ sai. Một chứng từ có thể ghi sổ được nhưng được đưa vào năm hoặc kỳ không đúng nhu cầu báo cáo.

## 2. Thu thập yêu cầu trước khi thiết lập

Một yêu cầu “mở kỳ cho kế toán” chưa đủ cụ thể. Cần có dữ liệu sau:

| Nhóm yêu cầu | Câu hỏi cần trả lời |
|---|---|
| Lịch năm tài chính | Bắt đầu và kết thúc ngày nào? Gọi tên năm theo quy ước nào? |
| Kỳ thông thường | Theo tháng, tuần hoặc cấu trúc khác được hệ thống hỗ trợ? |
| Kỳ đặc biệt | Có cần tách điều chỉnh cuối năm không? Dùng bao nhiêu kỳ theo thiết kế? |
| Phạm vi tổ chức | Những company code nào dùng lịch và lịch khóa sổ giống nhau? |
| Ledger | Có một hay nhiều ledger? Có nhu cầu lịch khác theo ledger không? |
| Lịch vận hành | Ngày nào mở kỳ mới, khi nào dừng nhập hóa đơn, khi nào chỉ còn điều chỉnh GL? |
| Quyền | Ai được hạch toán nghiệp vụ thường xuyên, ai được hạch toán điều chỉnh? |
| Tích hợp | Những giao dịch MM, SD, CO, tài sản hoặc sản xuất nào phải tiếp tục chạy? |
| Triển khai | Hệ thống đã kích hoạt hoặc có dữ liệu chưa? Edition và release có giới hạn gì? |

Các quyết định tài chính nền tảng cần có người chịu trách nhiệm xác nhận. Không chọn lịch theo quốc gia một cách máy móc, cũng không giữ giá trị mặc định chỉ vì các trường đều hợp lệ.

Nếu hai công ty có lịch tài chính giống nhau nhưng lịch khóa sổ khác nhau, họ có thể cần **FYV giống nhưng PPV khác**. Ngược lại, hai mã variant khác nhau chưa chứng minh lịch thực tế khác nhau; phải đọc nội dung và quan hệ gán.

## 3. Thiết kế fiscal year variant

### 3.1. Năm dương lịch và năm tài chính

Một năm tài chính không bắt buộc trùng năm dương lịch. SAP xác định kỳ từ posting date và lưu số phát sinh theo từng kỳ, gồm kỳ đặc biệt theo cấu trúc đã thiết lập. [SAP Help – Fiscal Year and Fiscal Year Variant](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/7353d7531a4d424de10000000a174cb4.html).

Với năm dương lịch và kỳ theo tháng:

- Ngày 01/01 bắt đầu kỳ 1.
- Tháng 2 tương ứng kỳ 2.
- Tháng 12 tương ứng kỳ 12.
- Ngày 01/01 của năm sau thuộc năm tài chính mới.

Với năm bắt đầu từ tháng 4, tháng 1 không còn mặc nhiên là kỳ 1. Cần xác định cả số kỳ lẫn năm tài chính.

### 3.2. Year shift giải quyết cách gọi năm

Ví dụ độc lập: năm tài chính bắt đầu 01/04 và kết thúc 31/03, gọi năm theo **năm bắt đầu**. Khi đó:

| Khoảng ngày | Kỳ thông thường | Năm tài chính |
|---|---:|---|
| Tháng 4/2026 | 1 | 2026 |
| Tháng 12/2026 | 9 | 2026 |
| Tháng 1/2027 | 10 | 2026 |
| Tháng 2/2027 | 11 | 2026 |
| Tháng 3/2027 | 12 | 2026 |
| Tháng 4/2027 | 1 | 2027 |

Theo cách biểu diễn year shift trong cấu hình lịch không trùng năm dương lịch, các tháng đầu năm dương lịch có thể cần dịch về năm tài chính trước. SAP mô tả các giá trị year shift và ví dụ năm bắt đầu tháng 4. Phải xác định quy ước gọi năm trước khi nhập giá trị. [SAP Help – Fiscal Year and Calendar Year](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1952d7531a4d424de10000000a174cb4.html?version=2023.latest).

Một doanh nghiệp gọi năm theo năm kết thúc có thể cần cách ánh xạ khác. Chỉ ghi “April–March” chưa đủ để xác nhận year shift.

### 3.3. Year-independent và year-dependent

Trong mô hình cấu hình hỗ trợ các lựa chọn này:

- **Year-independent:** quy tắc lặp lại theo cấu trúc đã định; không phải khai báo lại toàn bộ lịch cho từng năm.
- **Year-dependent:** chi tiết kỳ phụ thuộc năm; cần dữ liệu cho những năm sẽ sử dụng.

Lịch theo tuần hoặc có ngày kết thúc kỳ thay đổi cần được thiết kế và kiểm tra theo năm tương ứng. Không suy rằng mọi edition đều cho định nghĩa cùng cấu trúc hoặc cùng số kỳ.

Khi duy trì các ranh giới kỳ, kiểm thử cả năm nhuận. Tài liệu SAP về cấu hình non-calendar FYV lưu ý ranh giới tháng 2 phải xử lý đúng ngày 29/02; một cấu hình chỉ được thử bằng ngày 28/02 có thể bỏ sót lỗi. [SAP Help – Fiscal Year and Calendar Year](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1952d7531a4d424de10000000a174cb4.html?version=2023.latest).

Không thay FYV đang được dùng chỉ để sửa nhanh một thiếu sót của một năm. Trước hết xác định phạm vi lịch, dữ liệu đã phát sinh và cách xử lý được hỗ trợ.

### 3.4. Kỳ thông thường và kỳ đặc biệt

Kỳ đặc biệt là phần mở rộng của kỳ thông thường cuối năm để tách các bút toán điều chỉnh. Nó không tạo thêm tháng dương lịch.

Với ví dụ FYV có 12 kỳ thông thường và 4 kỳ đặc biệt, các kỳ đặc biệt thường được biểu diễn là 13–16. Muốn ghi vào kỳ đặc biệt, posting date phải thuộc kỳ thông thường cuối cùng và ứng dụng cần cho nhập kỳ phù hợp. Ngày thuộc kỳ cuối không tự động đưa giao dịch vào kỳ 13. [SAP Help – Fiscal Year Variants](https://help.sap.com/docs/s4hana-best-practices/fiscal-year-variants-in-sap-s-4hana-cloud-public-edition/fiscal-year-variants?locale=en-US&state=PRODUCTION&version=2608).

Ví dụ với năm dương lịch:

| Dữ kiện | Cách hiểu |
|---|---|
| Posting date 31/12/2026, không nhập kỳ đặc biệt | Xác định kỳ thông thường 12 |
| Posting date 31/12/2026, nhập kỳ 13 hợp lệ | Có thể ghi vào kỳ 13 nếu cấu trúc, quyền và mở kỳ đều đáp ứng |
| Posting date 15/11/2026, cố nhập kỳ 13 | Không phù hợp điều kiện ngày thuộc kỳ cuối của ví dụ |
| Ngày nhập liệu thực tế là 10/01/2027 | Không tự quyết định năm/kỳ thay cho posting date |

Cần dùng ứng dụng hỗ trợ nhập special period theo tài liệu của ứng dụng. SAP có tùy chọn liên quan để trường Period sẵn sàng nhập khi xử lý journal entry; không mặc định mọi ứng dụng nguồn đều cho chọn kỳ đặc biệt. [SAP Help – Edit Options for Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5a06325798d8682be10000000a441470.html).

## 4. Thực hiện thiết lập FYV theo môi trường

### 4.1. Trình tự chung

1. Chốt lịch kế toán và bảng ánh xạ ngày đại diện.
2. Kiểm tra có variant được hỗ trợ đáp ứng yêu cầu hay không.
3. Xác định phạm vi company code và ledger sử dụng.
4. Đọc giới hạn thay đổi trước khi lưu hoặc kích hoạt.
5. Thực hiện lựa chọn hoặc cấu hình trong công cụ phù hợp.
6. Đọc lại giá trị và quan hệ gán.
7. Kiểm thử các ngày ở đầu/cuối kỳ, đầu/cuối năm và ngày nhuận.
8. Xác minh kết quả tại môi trường sẽ dùng cho kiểm thử và vận hành.

Đây là lựa chọn nền tảng, khác với việc mở kỳ hằng tháng.

### 4.2. SAP S/4HANA Cloud Public Edition

Trong CBC, primary finance settings gồm lựa chọn FYV và group currency. SAP nêu đây là quyết định một lần, không thể đổi sau khi lưu trong hoạt động ấy. Vì vậy phải kiểm tra trước Save, không chờ đến Complete Activity hoặc chờ có bút toán mới rà soát. [SAP Help – Specifying Primary Finance Settings](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/27a01436bfd244da8ce29b567813994d.html).

FYV chung của leading ledger không được thay tự do cho từng company code. Public Edition có khả năng alternative FYV cho non-leading ledger trong các điều kiện và giới hạn được SAP công bố. Không dùng khả năng đó như cách đổi lịch của leading ledger sau triển khai.

SAP nêu alternative FYV không gán cho leading ledger; việc gán cho company code ở non-leading ledger có điều kiện về dữ liệu và độ dài/ranh giới kỳ. Các lịch như 4-4-5 không được suy là dùng được theo mọi phương án alternative FYV. [SAP Help – Restrictions and Dependencies for Alternative Fiscal Year Variants](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/898187aca48441c793744f2f4e7019dd.html).

Nếu cần lịch đặc thù hoặc năm chuyển tiếp, tra giới hạn riêng. Chẳng hạn, SAP có tài liệu hạn chế shortened fiscal year trong Public Edition; không lấy một khả năng ở mô hình S/4HANA khác làm bằng chứng rằng Public Edition hỗ trợ tương tự. [SAP KBA 3668949 – Requirement of Shortened Fiscal Year Variant](https://userapps.support.sap.com/sap/support/knowledge/en/3668949).

### 4.3. Các môi trường S/4HANA dùng Customizing

Trong môi trường hỗ trợ Customizing tương ứng, duy trì hoặc chọn FYV, chi tiết kỳ và quan hệ gán qua các hoạt động Financial Accounting về fiscal year và posting periods. Đường dẫn và khả năng truy cập phụ thuộc edition/release.

Không áp dụng hướng dẫn mở SAP GUI hoặc chỉnh bảng trực tiếp cho Public Edition. Cũng không thay variant chuẩn đang dùng chung chỉ vì một công ty có nhu cầu khác.

Nếu hệ thống đã có dữ liệu, việc thay lịch cần được đánh giá như thay đổi cấu trúc kế toán. Phải xem tác động tới sổ cái, tài sản, chi phí, tồn kho, báo cáo và dữ liệu chuyển đổi; không xử lý như đổi một tham số vận hành thường kỳ.

## 5. Thiết kế posting period variant

### 5.1. Gán đúng phạm vi công ty và ledger

PPV chứa kiểm soát kỳ được mở. Trước khi sửa, đọc quan hệ gán để biết thay đổi ảnh hưởng những công ty nào và ledger nào.

Ví dụ: company code 1000 và 1100 cùng dùng PPV P001. Nếu chỉ công ty 1000 yêu cầu đóng AP sớm hơn mà bạn sửa dòng dùng chung, công ty 1100 cũng chịu tác động. Cần quyết định có nên dùng chung PPV theo lịch vận hành hay không.

Trong Public Edition, SAP công bố khả năng một PPV gán nhiều company code và hướng dẫn hoạt động cấu hình liên quan. Cách quản lý phụ thuộc release và môi trường, không phải chỉ chọn nhiều công ty khác PPV trên một màn hình rồi mở kỳ cùng lúc. [SAP KBA 3598811 – Assign one posting period variant to multiple company codes](https://userapps.support.sap.com/sap/support/knowledge/en/3598811).

### 5.2. Kiểm tra theo loại tài khoản

Các loại thường gặp:

| Loại | Ý nghĩa |
|---|---|
| + | Kiểm tra chung cho các loại tài khoản |
| S | G/L accounts |
| D | Khách hàng |
| K | Nhà cung cấp |
| A | Tài sản |
| M | Material G/L accounts |
| V | Contract accounts trong phạm vi dùng chức năng tương ứng |

SAP kiểm tra dòng + ở cấp chứng từ và loại tài khoản liên quan ở cấp dòng. Dòng + phải cho phép phạm vi kỳ cần dùng; mở riêng S nhưng + đóng vẫn không đủ. Nếu muốn xử lý khác nhau theo loại, phải duy trì các dòng liên quan để thể hiện chính sách ấy. Khoảng From Account/To Account là khoảng tài khoản G/L; với sổ phụ có thể liên quan tài khoản đối chiếu, không nhập mã nhà cung cấp thay cho số G/L. [SAP Learning – Managing Posting Periods](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-posting-periods).

Một chứng từ có nhiều loại dòng phải vượt kiểm tra áp dụng cho các dòng của nó. Việc S mở không làm một hóa đơn nhà cung cấp hợp lệ nếu phần K vẫn đóng.

### 5.3. Hai khoảng FI và quyền điều chỉnh

Các giao diện có thể biểu diễn hai khoảng theo số interval hoặc tên:

- Khoảng dành cho điều chỉnh, thường gắn interval 1.
- Khoảng nghiệp vụ thông thường, thường gắn interval 2.

Authorization group có thể giới hạn người được ghi vào khoảng điều chỉnh. Một kỳ thuộc cả khoảng thông thường đang mở không trở thành chỉ dành cho nhóm điều chỉnh chỉ vì bạn cũng đặt nó ở khoảng có authorization group. Cần kiểm tra hiệu lực của toàn bộ các khoảng.

Tài liệu SAP mô tả nhóm quyền ở interval 1 và yêu cầu quyền tương ứng. Đây là kiểm soát bổ sung, không thay thế quyền truy cập công ty, tài khoản hoặc quyền tạo chứng từ nói chung. [SAP Help – Opening and Closing Posting Periods](https://help.sap.com/doc/8353d7531a4d424de10000000a174cb4/700_SFIN3E%20006/en-US/eb7fd1538cdf4608e10000000a174cb4.html).

Trong Public Edition, kiểm tra quyền qua business role và restriction phù hợp. SAP có ví dụ một người được hạch toán kỳ hiện tại và kỳ điều chỉnh, người khác chỉ được kỳ hiện tại; quyền từ role khác có thể làm phạm vi thực tế rộng hơn dự kiến. [SAP Help – Example: How to Set Up Authorizations for Posting Periods](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/41da8ed581bb481ea07a791c5ff3c350.html?locale=en-US&q=upload+general+journal&state=PRODUCTION&version=2608.500).

### 5.4. Chú ý khoảng đi qua năm

Không chỉ đọc số tháng. Phải đọc **năm tài chính + kỳ** của cả đầu và cuối khoảng.

Một khoảng từ kỳ cuối năm này tới kỳ đầu năm sau có thể bao gồm kỳ đặc biệt ở giữa theo cách ứng dụng xử lý. SAP có ví dụ khoảng 2016/12 đến 2017/01 bao gồm cả 2016/13–16. Vì vậy, nếu muốn đóng các kỳ điều chỉnh, phải kiểm tra rõ hiệu lực khoảng thay vì chỉ nhìn hai đầu là tháng 12 và tháng 1. [SAP Help – Manage Posting Periods](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/98bd1b5825b0a107e10000000a441470.html).

Khi cần tách quyền cuối năm, thiết kế các khoảng theo chính sách và kiểm thử cả kỳ thường lẫn kỳ đặc biệt.

## 6. Ca thiết kế mở kỳ tháng có điều chỉnh

### 6.1. Dữ kiện và giả định

Ca độc lập dùng FYV K4, năm tài chính trùng năm dương lịch, ledger đang kiểm tra là 0L. Company code 1000 dùng PPV P001.

Yêu cầu tại thời điểm học tập:

- Tháng 12/2026 mở cho các nghiệp vụ của ca.
- Tháng 11/2026 chỉ mở cho bút toán GL của nhóm điều chỉnh CLS1.
- Giao dịch khách hàng, nhà cung cấp, tài sản và vật tư không được ghi tháng 11 trong ca này.
- Các kỳ khác đóng.
- Các quyền và dữ liệu khác của ca đều hợp lệ; không xét một khóa CO/MM phụ ở các kiểm tra chỉ dành cho GL.

Một cách biểu diễn chính sách:

| Dòng loại tài khoản | Khoảng điều chỉnh | Authorization group | Khoảng thông thường |
|---|---|---|---|
| + | 2026/11 đến 2026/11 | CLS1 | 2026/12 đến 2026/12 |
| S | 2026/11 đến 2026/11 | CLS1 | 2026/12 đến 2026/12 |
| K | Không mở trong ca | Không dùng | 2026/12 đến 2026/12 |
| D | Không mở trong ca | Không dùng | 2026/12 đến 2026/12 |
| A | Không mở trong ca | Không dùng | 2026/12 đến 2026/12 |
| M | Không mở trong ca | Không dùng | 2026/12 đến 2026/12 |

Nếu dùng V hoặc loại tài khoản khác, đánh giá và duy trì riêng theo nhu cầu. Bảng không yêu cầu mở tất cả loại tài khoản trong mọi hệ thống; nó thể hiện phạm vi giả định của ca.

Không nhập chuỗi “Không mở trong ca” vào trường cấu hình. Dùng chức năng đóng/reset hoặc giá trị được ứng dụng hỗ trợ và đọc lại hiệu lực.

### 6.2. Ma trận kiểm tra

| Ca | Người dùng | Giao dịch | Posting date | Kỳ vọng về kiểm soát kỳ |
|---|---|---|---|---|
| P-01 | Người thường | Bút toán chỉ GL | 05/12/2026 | Được phép theo kỳ |
| P-02 | Người thường | Bút toán chỉ GL | 25/11/2026 | Bị chặn vì không có quyền điều chỉnh |
| P-03 | Người có CLS1 | Bút toán chỉ GL | 25/11/2026 | Được phép theo kỳ |
| P-04 | Người có CLS1 | Hóa đơn nhà cung cấp hợp lệ | 25/11/2026 | Bị chặn do phạm vi K không mở |
| P-05 | Người có CLS1 | Bút toán chỉ GL | 20/10/2026 | Bị chặn vì kỳ ngoài phạm vi |
| P-06 | Người thường | Giao dịch có khách hàng hợp lệ | 05/12/2026 | Được phép về điều kiện kỳ; vẫn phải qua kiểm tra khác |

“Được phép theo kỳ” chưa hứa rằng giao dịch chắc chắn hạch toán được. Thiếu dữ liệu, tài khoản khóa hoặc lỗi khác vẫn có thể chặn. Ngược lại, một giao dịch thiếu dữ liệu bị từ chối không chứng minh kiểm soát kỳ đã đúng; cần đầu vào hợp lệ để kiểm tra nguyên nhân kỳ.

Nếu P-02 lại hạch toán được, kiểm tra xem tháng 11 có còn mở trong khoảng thông thường, có dòng/phạm vi khác áp dụng hoặc user có role khác cấp quyền rộng không. Không kết luận ngay PPV không hoạt động.

### 6.3. Chuyển sang kỳ mới

Khi đến hạn chuyển từ tháng 12 sang tháng 1, không chỉ đổi “12” thành “1”. Cần đặt đúng năm 2027, xem phần điều chỉnh năm 2026 còn cần mở không và đọc lại toàn bộ phạm vi.

Nếu ứng dụng hỗ trợ lịch chạy tự động, kiểm tra thời điểm thực thi, trạng thái job và kết quả sau chạy. Không lấy việc đã tạo lịch làm bằng chứng kỳ mới đã mở.

SAP Public Edition hỗ trợ mở kỳ bằng Manage Posting Periods và lập lịch theo chức năng hiện hành; các lựa chọn Normal, Adjustment và CO-Related cần được xử lý đúng mục đích. [SAP Help – Opening and Closing Posting Periods trong Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/a11940e4f97143d98a82e4741827e580.html?locale=en-).

## 7. Ca kỳ đặc biệt cuối năm

Ca này độc lập với cấu hình mở kỳ tháng ở trên. Giả sử:

- FYV có 12 kỳ thông thường và các kỳ đặc biệt đã được định nghĩa.
- Kỳ 13/2026 được mở cho GL với nhóm CLS1.
- Kỳ 1/2027 mở cho hoạt động thông thường.
- Kỳ thường 12/2026 và các kỳ đặc biệt khác không nằm trong phạm vi được phép của ca.
- Các dòng kiểm soát chung và GL đã được duy trì phù hợp.

Bốn tình huống cần phân biệt:

| Posting date và thao tác | Người dùng | Kết quả kỳ vọng |
|---|---|---|
| 31/12/2026, nhập special period 13 | Có CLS1 | Có thể hạch toán theo kiểm soát kỳ của ca |
| 31/12/2026, không nhập special period | Có CLS1 | Xác định kỳ thường 12, đang đóng nên không được coi là ca kỳ 13 |
| 15/11/2026, nhập special period 13 | Có CLS1 | Không phù hợp điều kiện ngày cho kỳ đặc biệt |
| 05/01/2027, kỳ thông thường | Người thường | Xác định kỳ 1/2027 và được phép về kỳ |

Điểm cần kiểm chứng là cả ngày, năm tài chính và số kỳ trên chứng từ sau ghi sổ. Không chỉ tìm tổng số tiền trong báo cáo năm rồi kết luận đúng kỳ đặc biệt.

Một bút toán 1.000.000 VND vào kỳ 13 phải được báo cáo tách đúng theo lựa chọn kỳ. Nếu báo cáo đang cộng kỳ 1–16, số tổng có thể đúng dù người kiểm tra chưa biết số ấy nằm ở kỳ 12 hay 13. Luôn giữ cùng điều kiện ledger, công ty, tiền tệ và phạm vi kỳ khi đối chiếu.

## 8. Liên hệ với MM, SD, CO, sản xuất và tài sản

### 8.1. Mở FI không thay thế mọi kiểm soát kỳ

Một giao dịch có thể vượt kiểm tra FI nhưng vẫn không chạy vì lớp kiểm soát của phân hệ nguồn. Ví dụ, các nghiệp vụ vật tư và Logistics Invoice Verification có điều kiện kỳ liên quan MM. SAP có tài liệu riêng cho lỗi allowed posting periods trong ứng dụng hóa đơn nhà cung cấp. Không coi việc mở dòng M trong PPV là đã mở toàn bộ cơ chế kỳ MM. [SAP KBA 2833921 – Allowed Posting Periods in Create Supplier Invoice](https://userapps.support.sap.com/sap/support/knowledge/en/2833921).

Với billing SD, cần đối chiếu ngày hạch toán thực tế chuyển sang FI và trạng thái kế toán. Tạo được hóa đơn bán hàng chưa chứng minh journal entry đã được ghi vào kỳ mong muốn.

Với tài sản, kiểm tra các điều kiện năm và hoạt động Asset Accounting liên quan. Không mở FI rồi bỏ qua trạng thái của các bước tài sản.

### 8.2. CO-Related Periods và kỳ Cost Accounting

CO-Related Periods điều khiển journal entry phát sinh từ các giao dịch CO theo phạm vi hỗ trợ. Nếu có giá trị ở khoảng này, các posting liên quan được kiểm tra theo khoảng đó; khi không duy trì, cơ chế áp dụng các khoảng FI liên quan theo tài liệu. Không mở interval 3 chỉ vì một bút toán GL trực tiếp bị chặn.

Ngoài ra, kiểm soát kỳ theo business transaction của Cost Accounting là lớp riêng. SAP Public Edition có Manage Posting Periods – Cost Accounting; tài liệu phân biệt nó với phần CO-Related Periods của ứng dụng quản lý kỳ FI. [SAP KBA 3027814 – Background of Manage Posting Periods – Cost Accounting](https://userapps.support.sap.com/sap/support/knowledge/en/3027814).

Do đó, trước một lỗi phân bổ chi phí hoặc quyết toán, xác định:

1. Giao dịch nào khởi tạo posting?
2. Company code, ledger, năm/kỳ và business transaction nào liên quan?
3. Kiểm soát FI nào áp dụng?
4. Kiểm soát CO nào còn đóng?
5. Quy trình nguồn còn điều kiện gì chưa thỏa mãn?

Các luồng sản xuất có thể tạo tiêu hao, xác nhận và chi phí theo nhiều bước. Kế hoạch mở kỳ phải cho phép đúng các bước cần chạy, không mở rộng mọi loại giao dịch để xử lý một công việc còn thiếu.

## 9. Quy trình cấu hình và vận hành có bằng chứng

### Bước 1 — Chốt thiết kế lịch và khóa sổ

Tách tài liệu lịch FYV khỏi lịch mở/đóng PPV. Ghi các ngày đại diện, kỳ đặc biệt, vai trò và thời điểm cho phép điều chỉnh.

### Bước 2 — Kiểm tra quan hệ sử dụng

Đọc company code, ledger, FYV và PPV thực tế. Liệt kê các đối tượng dùng chung trước khi sửa.

### Bước 3 — Thực hiện đúng loại thay đổi

Lựa chọn hoặc định nghĩa FYV là công việc nền tảng. Tạo/gán PPV là thiết kế kiểm soát. Mở/đóng phạm vi kỳ là vận hành thường kỳ. Không gom ba việc vào một thao tác để xử lý lỗi.

Trong Public Edition, dùng các hoạt động cấu hình và ứng dụng hiện hành. Mở/đóng kỳ tại từng môi trường cần theo kế hoạch môi trường đó; không mặc định một thay đổi trạng thái vận hành ở nguồn sẽ tự được áp dụng giống hệt ở test và production.

### Bước 4 — Đọc lại giá trị có hiệu lực

Ghi cả năm, kỳ, loại tài khoản, khoảng tài khoản, nhóm quyền và quan hệ gán. Nếu có job, đọc trạng thái và nhật ký sau thực thi.

### Bước 5 — Kiểm thử ca được phép và bị chặn

Dùng người dùng có quyền nền giống nhau nhưng khác quyền điều chỉnh cần kiểm tra. Dùng dữ liệu hợp lệ, ghi rõ kỳ vọng và nguyên nhân từ chối thực tế.

### Bước 6 — Kiểm tra luồng tích hợp đại diện

Chọn ca phù hợp với phạm vi thay đổi: hóa đơn nhà cung cấp, billing, chuyển động hàng, phân bổ hoặc hoạt động tài sản. Không tạo một bộ chứng từ mới nếu chỉ cần kiểm tra readback của một thay đổi nhỏ; nhưng nếu yêu cầu đã bao gồm luồng tích hợp thì phải có bằng chứng đúng phạm vi.

### Bước 7 — Đóng cửa sổ điều chỉnh khi hoàn tất

Nếu kỳ cũ chỉ được mở tạm cho việc cụ thể, ghi người chịu trách nhiệm đóng lại và đọc lại trạng thái. Kiểm tra báo cáo sau điều chỉnh và lưu chứng từ đã phát sinh. Đóng kỳ không tự đảo những bút toán đã ghi trong lúc kỳ còn mở.

## 10. Chẩn đoán khi bị báo kỳ đóng hoặc sai năm/kỳ

| Hiện tượng | Cần kiểm tra trước |
|---|---|
| Ngày tháng 2 ra kỳ 11 | FYV có phải bắt đầu tháng 4 không; có đúng thiết kế không |
| Kỳ có số đúng nhưng năm sai | Year shift và quy ước gọi năm |
| FYV đúng nhưng hạch toán bị chặn | PPV, năm/kỳ đang mở và quyền |
| S mở nhưng chứng từ GL vẫn bị chặn | Dòng +, phạm vi tài khoản và quyền điều chỉnh |
| GL điều chỉnh được, AP không được | Dòng K và tài khoản đối chiếu/phạm vi áp dụng |
| User thường hạch toán được kỳ chỉ dành nhóm đóng sổ | Khoảng thông thường chồng lấn và tổng quyền hiệu lực |
| Đã mở FI nhưng CO vẫn lỗi | CO-Related và kỳ Cost Accounting của giao dịch |
| Hóa đơn logistics báo allowed periods | Kỳ MM và điều kiện ứng dụng nguồn ngoài PPV |
| Kỳ 13 không nhập được | FYV, ngày thuộc kỳ cuối, ứng dụng và tùy chọn nhập kỳ |
| Job tạo rồi nhưng kỳ chưa đổi | Thời gian chạy, trạng thái job, log và readback |

Một hóa đơn có document date tháng 11 nhưng posting date tháng 12 không tự động phải ghi vào kỳ 11. Cần phân biệt ngày chứng từ, ngày hạch toán và ngày nhập. Ngày hạch toán phải có căn cứ nghiệp vụ; không chọn ngày mở bất kỳ để né kiểm soát.

Khi báo lỗi, giữ nguyên thông báo và thông tin đầu vào. Không mở cả năm để xác định xem lỗi có hết không. Nếu cần mở lại kỳ đã khóa, xác định phạm vi nghiệp vụ, loại tài khoản, người dùng, thời hạn và tác động báo cáo trước khi làm.

## 11. Bài tập tự thực hành

Các bài độc lập; không cộng dồn trạng thái mở kỳ giữa các bài.

### Bài 1 — Ánh xạ năm tài chính

Thiết kế dùng năm từ 01/04 đến 31/03, gọi theo năm bắt đầu, mỗi tháng một kỳ. Xác định năm tài chính và kỳ cho:

1. 31/03/2027.
2. 01/04/2027.
3. 15/01/2027.
4. 30/09/2026.

Nếu một người nói 15/01/2027 thuộc kỳ 1 năm 2027, bạn cần đối chiếu giả định nào?

### Bài 2 — FYV và PPV

Hai công ty có cùng lịch năm dương lịch. Công ty A đóng giao dịch nhà cung cấp ngày cuối tháng, công ty B cho phép thêm ba ngày.

1. Khác biệt này có buộc phải dùng FYV khác không?
2. Nếu dùng chung PPV, điều gì cần đánh giá?
3. Đối tượng nào thể hiện lịch mở/đóng thay vì cấu trúc năm?

### Bài 3 — Header và dòng tài khoản

Company code dùng K4. Dòng + chỉ mở kỳ 12/2026. Dòng S mở kỳ 11–12/2026. User có đủ quyền khác và muốn ghi một chứng từ chỉ GL vào 20/11/2026.

1. Có thể kết luận được phép chỉ từ dòng S không?
2. Cần sửa gì nếu chính sách thật sự cho phép bút toán đó?
3. Vì sao mở toàn bộ các kỳ không phải cách sửa phù hợp?

### Bài 4 — Quyền điều chỉnh

Khoảng điều chỉnh mở 11/2026 với nhóm CLS1. Khoảng thông thường cũng đang mở 11–12/2026. Người thường không có CLS1 vẫn ghi được GL tháng 11.

1. Hiện tượng có nhất thiết chứng minh lỗi phân quyền không?
2. Thiết kế khoảng đang có điểm nào cần kiểm tra?
3. Sau sửa, cần chạy những ca quyền nào?

### Bài 5 — Kỳ đặc biệt

FYV có 12 kỳ thường và 4 kỳ đặc biệt. Kỳ 13/2026 được mở đúng phạm vi; user có quyền.

1. Posting date 30/11/2026 có phù hợp ghi kỳ 13 không?
2. Posting date 31/12/2026 nhưng không chỉ định special period sẽ thuộc kỳ nào?
3. Cần xác minh gì trên chứng từ sau ghi sổ?

### Bài 6 — Hai lớp CO

Manage Posting Periods cho thấy phạm vi FI cần thiết đang mở. Một giao dịch phân bổ chi phí vẫn báo kỳ Cost Accounting đóng.

1. Có nên đổi FYV để xử lý không?
2. Cần kiểm tra ứng dụng và chiều kiểm soát nào?
3. Vì sao “FI mở” chưa đủ kết luận giao dịch được phép?

### Bài 7 — Báo cáo đúng tổng nhưng sai kỳ

Một bút toán điều chỉnh 2.500.000 VND dự kiến thuộc kỳ 13 nhưng thực tế vào kỳ 12. Báo cáo tổng kỳ 1–16 vẫn bằng số mong đợi.

1. Tổng đúng có chứng minh cấu hình và thao tác đúng không?
2. Cần dùng bộ lọc và chứng từ nào để phát hiện?
3. Có thể chỉ sửa báo cáo để xử lý bút toán sai kỳ không?

## 12. Gợi ý tự đối chiếu

### Bài 1

| Ngày | Năm tài chính | Kỳ |
|---|---:|---:|
| 31/03/2027 | 2026 | 12 |
| 01/04/2027 | 2027 | 1 |
| 15/01/2027 | 2026 | 10 |
| 30/09/2026 | 2026 | 6 |

Nhận định tháng 1 là kỳ 1 đang dùng giả định năm dương lịch. Cần đối chiếu FYV và quy ước gọi năm; không chỉ nhìn năm của ngày trên lịch.

### Bài 2

Hai công ty có thể dùng FYV giống nhau vì cấu trúc năm giống nhau. Lịch khóa sổ khác thuộc thiết kế PPV và phạm vi mở kỳ.

Nếu dùng chung PPV, phải xem thay đổi có làm hai công ty cùng mở/đóng ngoài chính sách không. Cần thiết kế quan hệ dùng chung hoặc tách phù hợp với khả năng hệ thống.

### Bài 3

Dòng + không mở tháng 11 nên chỉ nhìn S là thiếu. Nếu chính sách cho phép, thiết lập phải đồng bộ dòng chung và dòng chi tiết đúng phạm vi, kèm quyền cần thiết.

Mở cả năm sẽ cho phép thêm những kỳ không thuộc yêu cầu. Cách sửa cần thể hiện đúng phạm vi tháng 11 và những loại tài khoản/người dùng được phép.

### Bài 4

Không nhất thiết là lỗi. Tháng 11 đang thuộc khoảng thông thường, nên người không có quyền điều chỉnh vẫn có thể được phép theo khoảng ấy.

Cần kiểm tra chồng lấn các khoảng và tổng quyền user. Sau sửa, kiểm thử người thường kỳ hiện tại, người thường kỳ điều chỉnh, người có CLS1 kỳ điều chỉnh và một kỳ ngoài mọi phạm vi.

### Bài 5

Ngày 30/11 không thuộc kỳ thường cuối của FYV giả định nên không phù hợp điều kiện ghi kỳ 13.

Ngày 31/12 không chỉ định kỳ đặc biệt sẽ được ánh xạ về kỳ thường 12. Cần kiểm tra trên chứng từ cả posting date, fiscal year, period, ledger và company code, rồi đối chiếu báo cáo cùng phạm vi.

### Bài 6

Không đổi FYV. Cần kiểm tra Manage Posting Periods – Cost Accounting theo company code, năm/kỳ và business transaction tương ứng, đồng thời xem CO-Related Periods nếu giao dịch cần kiểm tra lớp đó.

FI mở chỉ hoàn thành một phần điều kiện; lớp kiểm soát giao dịch CO vẫn có thể đóng.

### Bài 7

Tổng kỳ 1–16 đã cộng cả hai nơi có thể chứa bút toán, nên không chứng minh đúng kỳ. Lọc riêng kỳ 12 và 13, giữ cùng ledger, công ty, tiền tệ và đọc chính journal entry.

Nếu bút toán sai kỳ, cần đánh giá cách điều chỉnh chứng từ theo quy trình và trạng thái. Đổi bộ lọc chỉ thay cách xem, không sửa được nguồn phát sinh.

## 13. Điểm cần giữ khi cấu hình và vận hành

- FYV xác định ngày thuộc năm/kỳ nào; PPV xác định phạm vi được hạch toán.
- Không coi tháng dương lịch, kỳ thông thường và kỳ đặc biệt là cùng một khái niệm.
- Quyết định lịch tài chính nền tảng phải được kiểm tra trước mốc hạn chế thay đổi.
- Đọc cả dòng +, dòng chi tiết, khoảng tài khoản và quan hệ gán dùng chung.
- Kiểm tra quyền điều chỉnh cùng mọi khoảng mở có hiệu lực.
- FI, CO, MM và quy trình nguồn có thể có các lớp kiểm soát khác nhau.
- Kiểm thử ngày ranh giới và ca bị chặn, không chỉ một bút toán hạch toán thành công.
- Đối chiếu chứng từ và báo cáo theo cùng ledger, company code, năm, kỳ và tiền tệ.

Một cấu hình năm/kỳ đúng tạo ra lịch kế toán nhất quán và giới hạn hạch toán phù hợp với công việc. Khi có sai lệch, người làm SAP Functional cần chứng minh nó bắt đầu từ ánh xạ lịch, phạm vi mở kỳ, quyền hay quy trình nguồn, rồi sửa đúng nơi đã được bằng chứng xác định.

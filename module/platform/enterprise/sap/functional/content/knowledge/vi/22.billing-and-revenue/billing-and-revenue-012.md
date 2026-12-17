# Truy phần đã nghiệm thu nhưng chưa lập hóa đơn từ dự án đến bút toán cuối kỳ

## 1. Mục tiêu và phạm vi

Một dự án có thể đã được khách nghiệm thu vào cuối tháng, nhưng hóa đơn chỉ lập đầu tháng sau. Khoản chênh lệch này có thể là khác kỳ hợp lệ. Nó cũng có thể che một lỗi thiếu bút toán doanh thu hoặc dữ liệu nạp vào báo cáo chưa đầy đủ. Chỉ nhìn danh sách hóa đơn sẽ không phân biệt được hai trường hợp.

Bài học thuộc SAP_FUNCTIONAL, tập trung vào truy vết từ dự án và WBS đến giờ công, chi hộ, nghiệm thu, billing, bút toán ghi nhận và số dư cuối kỳ. Người học cần chứng minh cả sự kiện nghiệp vụ lẫn dữ liệu kế toán, không chỉ tìm một con số đúng trên báo cáo tổng.

Sau bài, người học có thể:

- Phân biệt giờ thực làm, giờ được duyệt, giờ được khách nghiệm thu, doanh thu, hóa đơn và tiền thu.
- Lập hồ sơ phần đã nghiệm thu chưa lập hóa đơn ở đúng dự án/WBS và đúng kỳ.
- Giải thích bút toán tháng 6 và việc chuyển khoản đã ghi nhận sang phải thu khi lập INV-10 tháng 7.
- Kiểm tra không ghi doanh thu hai lần ở nghiệm thu và hóa đơn.
- Đối chiếu hai bản sao sổ dịch vụ để phân biệt khác kỳ với thiếu dòng dữ liệu.
- Giữ nguyên ngày hạch toán nguồn, thời điểm nạp, cutoff và khóa chống ghi trùng.
- Báo cáo doanh thu, chi phí, lãi gộp, phải thu và khoản chưa lập hóa đơn mà không cộng dồn các số dư cuối kỳ.

**Bài dùng dữ liệu DV-07 do tình huống cung cấp. Đây là dữ liệu thực hành, chưa có thao tác hoặc bút toán nào được thực hiện trên SAP.** Các tên chứng từ HD-07, TS-10, REV-06/10 hay INV-10/10 là nhãn của bài; khi thực hành phải giữ thêm mã chứng từ hệ thống thật.

Trọng tâm là nhánh dự án PS-07 qua tháng 6 và tháng 7, cùng phép thử hai bản sao Đủ/Lỗi của WBS-10. Các biến thể ngân sách, cam kết, quyết toán nội bộ và hồ sơ sửa chữa SC-07 không thuộc phép cộng trong bài này.

## 2. Quy ước bắt buộc của DV-07

### 2.1. Hợp đồng, đối tượng và nguyên tắc

Hợp đồng **HD-07** của **KH-07** bằng VND, bỏ qua thuế. Dự án **PS-07** có:

- **WBS-10:** tư vấn.
- **WBS-20:** triển khai.

Chỉ giờ đã được duyệt **và** khách nghiệm thu mới được tính phí; đơn giá bán **1.000.000 đồng/giờ**. Chi phí nội bộ là **400.000 đồng cho mỗi giờ thực làm**, kể cả giờ bị trả hồ sơ. Chi hộ được khách duyệt thu lại đúng giá. Chi phí phát sinh ở tháng nào được ghi ở tháng đó, không vốn hóa.

**Trong riêng tình huống này, doanh thu phát sinh khi khách nghiệm thu; hóa đơn lập sau.** Tranh chấp giá không tự đảo nghiệm thu. Chỉ khi hai bên ký giảm giá mới điều chỉnh doanh thu theo dữ kiện.

Đây là quy ước mô phỏng để thử báo cáo. Nó không phải kết luận rằng mọi dự án SAP hoặc mọi hợp đồng dịch vụ phải ghi nhận doanh thu theo cùng một cách.

### 2.2. Không thay quy ước bằng cơ chế SAP mặc định

SAP có nhiều phương pháp revenue recognition cho dự án. Phương pháp được áp dụng phụ thuộc contract type, recognition key và cấu hình; các sự kiện time/cost/billing có thể tham gia tính toán. Không được chọn một key có sẵn rồi giả định nó tự chờ đúng biên bản nghiệm thu của DV-07.

Tài liệu SAP Learning mô tả nhiều phương pháp theo Time and Expenses, Fixed Price và Periodic Services; đồng thời phân biệt billed revenue, revenue adjustments và recognized revenue. Điều này cho thấy phải xác minh phương pháp và dữ liệu đầu vào thay vì đồng nhất hóa đơn với doanh thu được ghi nhận. [SAP Learning – Explaining Revenue Recognition Methods](https://learning.sap.com/courses/exploring-sales-intercompany-processes-in-sap-s-4hana-cloud-public-edition-professional-services/explaining-revenue-recognition-methods_c6dca6c7-0ef8-4eec-b07e-4844136a08e0)

Trong DV-07, nếu hệ thống chưa có cấu hình bảo đảm gate nghiệm thu, bài chọn **mô hình sổ dịch vụ và bảng bút toán mô phỏng theo nghiệm thu** làm chuẩn kiểm chứng. Khi thực hành SAP, ghi rõ cách ánh xạ mô hình này sang chức năng thực tế, bao gồm các bút toán điều chỉnh nếu billing thông thường ghi Có doanh thu.

Không chạy đồng thời một mô hình thủ công và một cơ chế tự động cho cùng số tiền mà không kiểm soát, vì có thể nhân đôi doanh thu hoặc khoản chưa lập hóa đơn.

### 2.3. Những dữ kiện không phải khối lượng mới

Báo giá BG-07 dự kiến **20 giờ**. Đây là kế hoạch, không tự là doanh thu. Đề nghị thêm **2 giờ chưa được duyệt không nằm trong bảng giờ**, nên không cộng vào giờ thực làm, giờ đủ điều kiện hoặc chi phí của bộ số liệu chính.

TS-20R là duyệt bổ sung **đúng 3 giờ đã có trong TS-20**, không phải 3 giờ làm mới. Không ghi thêm chi phí 3 × 400.000 ở tháng 7. Nếu thật sự có thời gian sửa hồ sơ phát sinh ngoài dữ kiện, phải có thông tin riêng; bài không tự bịa thêm.

WBS-20 chỉ được nghiệm thu sau WBS-10. Điều kiện thứ tự được đáp ứng khi AC-07 diễn ra ngày 05/07, sau AC-06 ngày 30/06. Không dùng 5 giờ WBS-20 đã duyệt trước tháng 6 để bỏ qua việc hoãn nghiệm thu toàn WBS-20.

### 2.4. Các đại lượng và tên gọi trong báo cáo

| Đại lượng | Ý nghĩa trong DV-07 |
|---|---|
| Giờ thực làm | Giờ đã phát sinh công việc theo dữ kiện, dùng tính chi phí |
| Giờ được duyệt | Giờ đã qua kiểm tra nội bộ, chưa tự đủ nghiệm thu |
| Giờ khách nghiệm thu | Giờ đã được khách chấp nhận theo biên bản đúng phạm vi |
| Doanh thu | Giá trị được ghi theo nghiệm thu, trừ giảm giá khi ký đúng kỳ |
| Hóa đơn thuần | Giá trị hóa đơn trong kỳ, trừ chứng từ giảm giá đúng kỳ |
| Thu tiền | Dòng tiền khách thực trả theo dữ kiện |
| Phải thu | Nghĩa vụ từ hóa đơn sau các điều chỉnh và thanh toán |
| Đã nghiệm thu chưa lập hóa đơn | Giá trị đã ghi doanh thu nhưng chưa được chuyển sang hóa đơn theo ca |
| Chi phí | Chi phí thực làm và chi phí ngoài công phát sinh, không chờ nghiệm thu |
| Lãi gộp | Doanh thu trừ chi phí của kỳ hoặc WBS trong phạm vi ca |

Trong bài, tên “đã nghiệm thu chưa lập hóa đơn” mô tả một chỉ tiêu kiểm soát của DV-07. Khi ánh xạ vào tài khoản hợp đồng/tài sản hoặc các tài khoản accrued revenue/WIP trong hệ thống thật, cần xác nhận cách phân loại với FI. Không mặc định mọi từ “WIP” đều là chi phí vốn hóa; ca này quy định chi phí không vốn hóa.

## 3. Dữ kiện để tự tái hiện hai kỳ

### 3.1. Lịch giao dịch liên quan

| Ngày năm 2026 | Chứng từ | Dữ kiện dùng trong bài |
|---|---|---|
| 25/06 | TS-10 | 12 giờ WBS-10, tất cả được duyệt |
| 26/06 | TS-20 | 8 giờ WBS-20; 5 giờ được duyệt, 3 giờ trả về vì thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10 600.000 được thu lại; chi phí nội bộ WBS-20 400.000 tự chịu |
| 30/06 | AC-06 | Khách nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn bộ WBS-20 |
| 02/07 | INV-10 | Lập hóa đơn cho AC-06 |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ của TS-20; không thêm giờ làm hoặc chi phí |
| 05/07 | AC-07, INV-20 | Nghiệm thu và lập hóa đơn 8 giờ WBS-20 |
| 08/07 | PAY-07 | Khách trả 18.600.000: hết INV-10 và 6.000.000 của INV-20 |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20; khoản chưa trả còn lại vẫn phải thu |

Chốt tháng theo giờ Việt Nam. Trong phép thử dữ liệu ở phần sau, mỗi lượt lấy số lúc **18:00**; các timestamp nguồn 17:00 và 09:00 phải được giữ nguyên.

### 3.2. Ma trận giờ công tại cuối tháng 6

| WBS | Thực làm | Được duyệt đến 30/06 | Khách nghiệm thu đến 30/06 | Chưa nghiệm thu |
|---|---:|---:|---:|---:|
| WBS-10 | 12 giờ | 12 giờ | 12 giờ | 0 |
| WBS-20 | 8 giờ | 5 giờ | 0 giờ | 8 giờ |
| PS-07 | 20 giờ | 17 giờ | 12 giờ | 8 giờ |

Ba con số **20, 17 và 12** trả lời ba câu hỏi khác nhau:

- 20 giờ quyết định công thực làm trong phạm vi chi phí.
- 17 giờ mô tả trạng thái duyệt nội bộ cuối tháng 6.
- 12 giờ là phần đủ điều kiện doanh thu công tại cutoff theo quy tắc ca.

Không dùng 17 giờ × 1 triệu để ghi 17 triệu doanh thu tháng 6. Không dùng 20 giờ × 1 triệu để ghi 20 triệu. Toàn bộ WBS-20 đã được hoãn nghiệm thu ở AC-06.

### 3.3. Chi phí tháng 6

~~~text
WBS-10:
  Công = 12 × 400.000 = 4.800.000
  Chi hộ = 600.000
  Tổng = 5.400.000 đồng

WBS-20:
  Công = 8 × 400.000 = 3.200.000
  Chi phí nội bộ tự chịu = 400.000
  Tổng = 3.600.000 đồng

PS-07:
  5.400.000 + 3.600.000 = 9.000.000 đồng
~~~

Trong DV-07, 600.000 chi hộ được tính vào cả chi phí và phần thu lại đúng giá. Đây là cách trình bày của ca để đối chiếu. Không tự đổi sang trình bày net agency hoặc bỏ khỏi chi phí nếu chưa có yêu cầu và thiết kế khác.

3 giờ TS-20 bị trả hồ sơ vẫn nằm trong 8 giờ thực làm, nên chi phí 1.200.000 của phần đó đã có trong 3.200.000. Không loại chúng khỏi tháng 6 vì chưa được duyệt, cũng không ghi lại tháng 7 sau TS-20R.

### 3.4. Giá trị được nghiệm thu cuối tháng 6

~~~text
Công WBS-10 = 12 × 1.000.000 = 12.000.000
Chi hộ WBS-10 được nghiệm thu = 600.000

AC-06 = 12.600.000 đồng

WBS-20 tại 30/06:
  Giá trị đủ nghiệm thu = 0
  Doanh thu = 0
~~~

Khoản 400.000 chi phí nội bộ WBS-20 không được thu lại; không cộng vào AC-07 hoặc INV-20. Giá trị nghiệm thu tháng 7 của WBS-20 trước giảm giá chỉ là 8 × 1.000.000 = 8.000.000.

## 4. Chuỗi bằng chứng từ hợp đồng đến bút toán

### 4.1. Bản đồ truy vết của DV-07

~~~text
HD-07 / KH-07
     ↓
PS-07
 ┌───────────────┴────────────────┐
WBS-10                         WBS-20
TS-10 + EX-07                 TS-20 + EX-07
     ↓                          ↓
AC-06 30/06                  TS-20R 04/07
     ↓                          ↓
REV-06/10 30/06              AC-07 05/07
     ↓                          ↓
Khoản chưa hóa đơn           Doanh thu WBS-20
     ↓                          ↓
INV-10/10 02/07              INV-20 05/07
     └─────────────┬────────────┘
                PAY-07 08/07
                     ↓
                CM-07 12/07
                     ↓
        AR còn 1.500.000 theo ca
~~~

Sơ đồ là quan hệ nghiệp vụ cần kiểm chứng; không khẳng định mọi hệ thống sẽ có một node SAP tên AC-06 hay REV-06. Có thể nghiệm thu nằm trong attachment, workflow hoặc hệ thống nguồn được chấp thuận. Phải ghi mã thật và cách nối.

CM-07 chỉ liên quan INV-20/WBS-20. Không phân bổ giảm giá 500.000 sang WBS-10 vì cùng project hoặc cùng payer.

### 4.2. Ma trận bằng chứng tối thiểu

| Kết luận | Bằng chứng cần nối được |
|---|---|
| 20 giờ thực làm | TS-10, TS-20, WBS và các dòng gốc |
| 17 giờ duyệt tháng 6 | Trạng thái/phê duyệt từng dòng đến cutoff |
| 12 giờ đủ doanh thu tháng 6 | TS-10 và AC-06 đúng phạm vi |
| 600.000 chi hộ được thu lại | EX-07, phê duyệt của khách và AC-06 |
| Doanh thu 12,6 triệu tháng 6 | AC-06 và bút toán nguồn REV-06/10 đúng kỳ |
| INV-10 không tạo doanh thu thêm | Billing/FI và bút toán điều chỉnh hoặc reclassification tương ứng |
| 8 giờ WBS-20 đủ điều kiện tháng 7 | TS-20/TS-20R và AC-07 |
| Thu 18,6 triệu | PAY-07 và phân bổ invoice |
| Giảm giá 0,5 triệu | Thỏa thuận ký và CM-07 đúng INV-20 |
| AR còn 1,5 triệu | FI customer items, payment allocation và credit memo |
| Báo cáo đích đầy đủ | Khóa nguồn/đích, số dòng, amount, kỳ và readback |

Một tổng 12,6 triệu đúng chưa đủ nếu được tạo từ 12,6 giờ công mà bỏ chi hộ hoặc gán nhầm WBS. Cần kiểm tra thành phần và nguồn.

### 4.3. Khóa nghiệp vụ và khóa kế toán

Khóa trong phép thử sổ dịch vụ gồm:

~~~text
Dự án + WBS + năm + chứng từ + dòng

PS-07 + WBS-10 + 2026 + REV-06 + 10
PS-07 + WBS-10 + 2026 + INV-10 + 10
~~~

Đây là hai khóa khác nhau. Việc cả hai amount cùng 12.600.000 không biến chúng thành duplicate: một khóa ghi nhận doanh thu, khóa còn lại chuyển sang phải thu.

Khi ánh xạ vào SAP, giữ thêm system/client, company code, ledger, fiscal year, journal entry và item thực tế. Một logical source line có thể ánh xạ tới nhiều dòng debit/credit hoặc nhiều journal entry; cần bảng liên kết, không ép một dòng nguồn bằng một dòng FI.

Bản sao Đủ và Lỗi là hai không gian thử nghiệm. Cùng logical key được phép xuất hiện một lần ở mỗi bản sao; không gộp chúng thành một ledger kinh doanh.

## 5. Chọn phương pháp mô phỏng và ánh xạ sang SAP

### 5.1. Chuẩn của bài là sự kiện nghiệm thu

Bài chọn một sổ sự kiện dịch vụ có các loại dòng rõ ràng:

| Loại dòng | Tác động |
|---|---|
| Thực làm/chi phí | Ghi chi phí kỳ phát sinh theo WBS |
| Nghiệm thu | Ghi doanh thu và khoản chưa lập hóa đơn |
| Billing | Chuyển khoản chưa hóa đơn sang phải thu; không ghi lại doanh thu đã có |
| Payment | Giảm phải thu theo phân bổ |
| Giảm giá ký kết | Giảm doanh thu thuần và phải thu theo invoice/WBS liên quan |

Sổ này là mô hình kiểm chứng, có thể dùng để tính tay hoặc đối chiếu với các bản trích xuất được phép. Trong bài, “bút toán mô phỏng” nghĩa là bảng debit/credit dự kiến, không phải journal entry đã post thật.

Các tài khoản được đặt tên theo chức năng, không cấp số G/L giả định như tài khoản bắt buộc. FI của hệ thống thật phải xác nhận account, posting eligibility, assignment và kỳ trước khi thực hành ghi sổ.

### 5.2. Nếu dùng revenue recognition tích hợp

Khi có giải pháp revenue recognition phù hợp, cần xác minh:

1. Project type, billing element hoặc WBS nào thực sự mang doanh thu.
2. Recognition method/key và các rule nguồn.
3. Sự kiện nào kích hoạt ghi nhận và điều kiện nghiệm thu được biểu diễn ra sao.
4. Cách time, cost, chi hộ, billed amount và credit memo ảnh hưởng giá trị.
5. Cách accrued/unbilled được chuyển, bù trừ hoặc điều chỉnh khi invoice phát sinh.
6. Ledger, accounting principle, account mapping và kỳ báo cáo.
7. Khả năng drill-down từ kết quả đến source posting.

SAP Event-Based Revenue Recognition – Projects cho phép xem các giá trị doanh thu/chi phí được nhận diện theo giao dịch dự án trong phạm vi hỗ trợ. Tuy nhiên, phải đọc thiết lập của đối tượng trước khi so kết quả với DV-07. [SAP Help – Event-Based Revenue Recognition – Projects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/4279c0edb8934bd3880e81679bcb2dc6.html)

Nếu phương pháp đang tính doanh thu ngay khi xác nhận giờ mà không chờ AC-06/AC-07, nó chưa thể hiện đúng quy ước ca. Không sửa bảng đáp án thành doanh thu 17 hoặc 20 triệu chỉ để khớp app. Ghi chênh lệch thiết kế, cách cấu hình/điều chỉnh được phê duyệt hoặc chuyển sang mô phỏng.

### 5.3. Nếu không có gate nghiệm thu tương ứng

Trong bài thực hành không có chức năng phù hợp, ghi rõ:

> Mô phỏng DV-07 bằng sổ sự kiện theo dự án/WBS và bảng bút toán theo nghiệm thu. Chưa giả định một recognition key chuẩn tự thực hiện gate AC-06/AC-07. Các bước billing, chuyển khoản chưa hóa đơn và giảm giá được đối chiếu bằng giá trị thuần theo kỳ.

Nếu cần chạy trên SAP sandbox, có thể dùng bút toán điều chỉnh G/L theo thiết kế được FI chấp thuận, đi cùng billing/AR chuẩn. Phải chỉ rõ phần nào do hệ thống sinh và phần nào là điều chỉnh mô phỏng. Không trực tiếp ghi vào reconciliation account bằng một general journal entry để giả làm chứng từ khách hàng.

Post General Journal Entries hỗ trợ general journal entries theo các điều kiện tài khoản và field status; tài khoản reconciliation hoặc chỉ automatic posting có giới hạn trong công cụ này. Vì thế, không coi app là công cụ thay thế mọi loại chứng từ SD/AR. [SAP Help – Post General Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/950f8054747b053de10000000a441470.html?q=extension+ledger)

### 5.4. Hai cách biểu diễn INV-10 nhưng cùng kết quả thuần

**Cách A — Dòng logic trong sổ dịch vụ.**

~~~text
INV-10 ngày 02/07:
Nợ Phải thu khách hàng                    12.600.000
    Có Khoản đã nghiệm thu chưa hóa đơn   12.600.000

Tác động doanh thu của dòng INV-10/10 = 0
~~~

Đây là biểu diễn kinh tế của phép thử đã cho.

**Cách B — Billing chuẩn cộng điều chỉnh/recognition.**

Một hệ thống có thể tạo invoice với dòng Có tài khoản billed revenue. Để đạt quy ước DV-07, phải có cơ chế bù/điều chỉnh tương ứng, ví dụ biểu diễn mô phỏng:

~~~text
Bước billing:
Nợ Phải thu khách hàng                    12.600.000
    Có Doanh thu do billing               12.600.000

Bước điều chỉnh tránh ghi hai lần:
Nợ Doanh thu do billing                   12.600.000
    Có Khoản đã nghiệm thu chưa hóa đơn   12.600.000

Kết hợp:
Nợ Phải thu khách hàng                    12.600.000
    Có Khoản đã nghiệm thu chưa hóa đơn   12.600.000

Tác động doanh thu thuần tháng 7 của INV-10 = 0
~~~

Bước điều chỉnh trên là cách giải thích mô phỏng, không khẳng định SAP tự tạo đúng hai journal entry hoặc đúng tên tài khoản như bảng. Cơ chế thật có thể dùng billed revenue, revenue adjustment, accrued/deferred và các dòng netting khác. Đọc toàn bộ tập postings được cấu hình.

Trong phép thử dữ liệu nguồn, INV-10/10 phải được chuẩn hóa thành một sự kiện chuyển 12,6 triệu với doanh thu bằng 0. Nếu trích dữ liệu từ nhiều FI line, giữ bảng mapping để cộng ra đúng logical event. Không gán mọi Có của invoice là doanh thu tăng thêm sau khi đã ghi REV-06.

### 5.5. Không phối hợp hai cách cùng một lần

Nếu đã dùng dòng logic AR/U trực tiếp trong sổ mô phỏng, không thêm toàn bộ invoice revenue rồi quên adjustment. Nếu dùng tập billing + recognition thật, không lại cộng dòng logic như một bút toán thứ ba.

Mỗi dòng phải có loại sự kiện, nguồn và cách đóng góp vào measure:

| Measure | REV-06/10 | INV-10/10 |
|---|---:|---:|
| Doanh thu được ghi nhận | +12.600.000 trong tháng 6 | 0 |
| Hóa đơn phát sinh | 0 | +12.600.000 trong tháng 7 |
| Khoản chưa lập hóa đơn | +12.600.000 | −12.600.000 |
| Phải thu | 0 | +12.600.000 |

Hai dòng cùng amount nhưng khác vai trò. Không loại một dòng vì trùng amount, cũng không cộng cả hai vào doanh thu.

### 5.6. Quy tắc đảo cuối kỳ phải được công bố

Baseline DV-07 dùng bút toán ghi nhận tháng 6 và chuyển khoản sang AR khi invoice đến. Không tự thêm một bút toán đảo ngày 01/07 mà đề không có.

Nếu sandbox dùng auto-reversal cho accrual, phải mô tả đầy đủ chuỗi reversal, invoice và adjustment để doanh thu thuần tháng 7 của INV-10 vẫn bằng 0, đồng thời số dư khoản chưa hóa đơn được xử lý đúng. Không chỉ lấy một phía reversal rồi làm mất doanh thu cả dự án.

Đối với bài học và phép thử hai bản sao, giữ đúng source events được cho: REV-06/10 ngày 30/06 và INV-10/10 ngày 02/07. Không thêm reversal giả vào bộ khóa kiểm tra.

## 6. Truy cuối tháng 6 từ WBS đến doanh thu chưa hóa đơn

### 6.1. Chọn cutoff và điều kiện nguồn

Cutoff nghiệp vụ là cuối tháng 6 theo giờ Việt Nam. Trong phép thử nguồn/đích, chốt **30/06/2026 18:00**.

Nguồn đã ghi **REV-06/10 trị giá 12.600.000 lúc 17:00 ngày 30/06**, dựa trên AC-06. Posting date của dòng nguồn là 30/06. Vì sự kiện và bút toán nguồn đã có trước cutoff, bản báo cáo đầy đủ phải có doanh thu tháng 6 tương ứng.

Không lấy ngày 02/07 của invoice để dời doanh thu này sang tháng 7. Ngược lại, nếu một hệ thống đích chưa nạp REV-06 thì không được khẳng định doanh thu nguồn chưa phát sinh.

### 6.2. Bút toán ghi nhận mô phỏng

~~~text
REV-06/10, ngày hạch toán 30/06/2026, WBS-10:

Nợ Khoản đã nghiệm thu chưa lập hóa đơn   12.600.000
    Có Doanh thu được ghi nhận            12.600.000
~~~

Có thể cần phân tích nội bộ 12 triệu tiền công và 600 nghìn chi hộ theo các dòng/tài khoản của hệ thống. Phép thử này gộp logical source line REV-06/10 thành 12,6 triệu đúng dữ kiện; không tự chia thành các key mới làm thay số dòng nguồn.

Chi phí tháng 6 được ghi theo chứng từ thực làm/chi phí, tổng 9 triệu:

| WBS | Chi phí công | Chi phí ngoài công | Tổng chi phí |
|---|---:|---:|---:|
| WBS-10 | 4.800.000 | 600.000 chi hộ | 5.400.000 |
| WBS-20 | 3.200.000 | 400.000 tự chịu | 3.600.000 |
| PS-07 | 8.000.000 | 1.000.000 | 9.000.000 |

Bảng không chỉ định đối ứng chi phí là cash, payable hay internal activity allocation vì dữ kiện không quy định cơ chế SAP cụ thể. Khi thực hành thật, tìm chứng từ phát sinh đúng và tránh ghi chi phí lần thứ hai chỉ để tái hiện bảng.

### 6.3. Báo cáo tháng 6

~~~text
Doanh thu = 12.600.000
Hóa đơn = 0
Thu tiền = 0
Chi phí = 9.000.000
Lãi gộp = 12.600.000 – 9.000.000 = 3.600.000

Phải thu theo hóa đơn cuối tháng = 0
Đã nghiệm thu chưa lập hóa đơn cuối tháng = 12.600.000
~~~

Số phải thu bằng 0 không có nghĩa không có quyền lợi kinh tế cần theo dõi. Trong quy ước ca, 12,6 triệu đang ở khoản đã nghiệm thu chưa lập hóa đơn, chưa ở AR hóa đơn.

WBS-20 có 3,6 triệu chi phí nhưng doanh thu tháng 6 bằng 0. Không treo chi phí sang tháng 7 để làm tháng 6 đẹp hơn; cũng không ghi doanh thu 8 triệu trước AC-07.

### 6.4. Kiểm tra theo WBS tại cuối tháng 6

| WBS | Doanh thu | Chi phí | Lãi gộp kỳ | Chưa hóa đơn |
|---|---:|---:|---:|---:|
| WBS-10 | 12.600.000 | 5.400.000 | 7.200.000 | 12.600.000 |
| WBS-20 | 0 | 3.600.000 | −3.600.000 | 0 |
| PS-07 | 12.600.000 | 9.000.000 | 3.600.000 | 12.600.000 |

Khoản lỗ kỳ của WBS-20 tháng 6 phản ánh chi phí đã có, nghiệm thu chưa có trong ca. Không có nghĩa toàn dự án cuối cùng lỗ; cần xem kỳ sau và tổng vòng đời.

“8 giờ WBS-20 chưa nghiệm thu” là một danh sách công việc còn điều kiện, không phải tự động khoản đã nghiệm thu chưa hóa đơn 8 triệu. Giữ amount dự kiến nếu cần vận hành, nhưng đặt tên khác với tài sản/khoản đã ghi doanh thu.

### 6.5. Hồ sơ chưa hóa đơn cần có gì?

Để bảo vệ khoản 12,6 triệu, nối được:

1. HD-07/KH-07 và đơn giá/điều kiện thu.
2. PS-07/WBS-10 và dòng TS-10.
3. Duyệt 12 giờ đúng trước cutoff.
4. EX-07 600.000 thu lại đúng giá.
5. AC-06 xác nhận 12 giờ và chi hộ, không bao WBS-20.
6. REV-06/10 ngày 30/06, timestamp 17:00, amount 12,6 triệu.
7. Số dư khoản chưa hóa đơn trong báo cáo/ledger.
8. Tình trạng chưa có invoice tại cutoff.
9. Owner và bước chuyển sang INV-10 sau đó.

Một worklist “To Bill” có thể hỗ trợ follow-up nhưng chưa thay thế toàn bộ bộ chứng cứ doanh thu. Phần được đề nghị billing và phần đủ điều kiện recognition có thể khác nhau theo phương pháp hệ thống.

## 7. Đầu tháng 7: chuyển khoản đã ghi nhận sang phải thu

### 7.1. INV-10 phải đi đúng AC-06/WBS-10

INV-10 ngày 02/07 lập cho AC-06, amount:

~~~text
12 giờ × 1.000.000 + 600.000 = 12.600.000 đồng
~~~

Trong phép thử, **INV-10/10** được ghi nguồn lúc **09:00 ngày 02/07**, posting date 02/07. Nó chuyển đúng 12,6 triệu từ khoản chưa hóa đơn sang AR.

Kiểm tra:

- Invoice thuộc KH-07/HD-07/PS-07 và WBS-10.
- Quantity công và chi hộ đúng phạm vi AC-06.
- Không có 5 giờ WBS-20 đã duyệt hoặc 3 giờ chưa duyệt bị đưa vào.
- Amount bằng số dư liên quan cần chuyển.
- FI/recognition combination không tăng lại doanh thu đã ghi tháng 6.
- Khoản chưa hóa đơn giảm đúng và AR tăng đúng.

### 7.2. Bút toán logic

~~~text
INV-10/10, ngày 02/07/2026, WBS-10:

Nợ Phải thu KH-07                         12.600.000
    Có Khoản đã nghiệm thu chưa hóa đơn   12.600.000
~~~

Sau dòng này, riêng WBS-10 và trước payment:

| Measure | Cuối 30/06 | Sau INV-10 ngày 02/07 |
|---|---:|---:|
| Doanh thu lũy kế | 12.600.000 | 12.600.000 |
| Hóa đơn lũy kế | 0 | 12.600.000 |
| Khoản chưa hóa đơn | 12.600.000 | 0 |
| AR | 0 | 12.600.000 |
| Chi phí lũy kế | 5.400.000 | 5.400.000 |

Đây là chuyển loại số dư, không phát sinh doanh thu 12,6 triệu lần nữa.

### 7.3. Ba lỗi cần phát hiện

**Lỗi 1 — Dời toàn bộ doanh thu sang invoice date.** Tháng 6 bị thiếu 12,6 triệu, tháng 7 bị tăng 12,6 triệu không đúng quy ước.

**Lỗi 2 — Ghi cả REV-06 và INV-10 vào doanh thu.** Doanh thu lũy kế WBS-10 sai thành 25,2 triệu trước điều chỉnh khác.

**Lỗi 3 — Có invoice nhưng không giảm khoản chưa hóa đơn.** AR tăng 12,6 triệu nhưng khoản chưa hóa đơn vẫn còn 12,6 triệu, làm trùng số dư. Cần đối chiếu bút toán chuyển hoặc recognition adjustment, không chỉ xem doanh thu P&L.

Không chữa lỗi bằng cách bỏ REV-06 khỏi báo cáo. Phải xác định đúng loại sự kiện và measure của mỗi dòng.

### 7.4. Quyền và tình trạng billing/FI vẫn phải kiểm tra

Một invoice saved hoặc một PDF không tự chứng minh FI đã chuyển AR. Khi hệ thống có nhiều bước, kiểm tra billing status, journal entry và postings điều chỉnh liên quan.

SAP phân biệt billing chưa posted, incomplete và completed, với các ngoại lệ accounting relevance. Vì vậy, cần đọc trạng thái thực tế và journal entry, không chỉ dựa vào số invoice. [SAP Help – Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html?locale=en-US&q=Schedule+Sales+Document+Output)

Trong DV-07, nguồn INV-10/10 đã ghi đúng theo dữ kiện. Phần kiểm tra hai bản sao sẽ kiểm tra việc nạp dòng này và REV-06, không tự đổi giả định thành invoice chưa posted.

## 8. WBS-20, thu tiền và giảm giá trong tháng 7

### 8.1. TS-20R không tạo công việc mới

Ngày 04/07, TS-20R chỉ duyệt bổ sung đúng 3 giờ của TS-20 đã làm ngày 26/06. Sau duyệt:

| Chỉ tiêu WBS-20 | Cuối tháng 6 | Sau TS-20R |
|---|---:|---:|
| Giờ thực làm lũy kế | 8 | 8 |
| Giờ được duyệt lũy kế | 5 | 8 |
| Chi phí công lũy kế | 3.200.000 | 3.200.000 |
| Chi phí ngoài công | 400.000 | 400.000 |
| Doanh thu trước AC-07 | 0 | 0 |

Không tạo thêm một dòng 3 giờ để “bù” vào timesheet và không ghi thêm 1,2 triệu chi phí tháng 7. Cần giữ quan hệ TS-20R → ba giờ của TS-20, cùng audit trail về trạng thái duyệt.

Ngày 04/07 chưa phải ngày doanh thu WBS-20 vì khách chỉ nghiệm thu vào ngày 05/07. Duyệt nội bộ và nghiệm thu là hai gate khác nhau.

### 8.2. AC-07 và INV-20 ngày 05/07

AC-07 nghiệm thu 8 giờ WBS-20 sau WBS-10:

~~~text
Doanh thu WBS-20 trước giảm giá = 8 × 1.000.000
                               = 8.000.000 đồng
~~~

Khoản 400.000 tự chịu trong EX-07 không được cộng thêm vào invoice. INV-20 là 8 triệu, không phải 8,4 triệu.

Trong mô hình logic có thể biểu diễn:

~~~text
AC-07:
Nợ Khoản đã nghiệm thu chưa hóa đơn      8.000.000
    Có Doanh thu WBS-20                  8.000.000

INV-20:
Nợ Phải thu KH-07                        8.000.000
    Có Khoản đã nghiệm thu chưa hóa đơn  8.000.000
~~~

Cùng ngày nghiệm thu và billing nên cuối ngày không còn số dư chưa hóa đơn của AC-07. Không cộng cả hai sự kiện thành doanh thu 16 triệu. Nếu hệ thống thực tế hợp nhất hoặc dùng tập recognition postings khác, kết quả thuần vẫn phải thể hiện doanh thu 8 triệu, AR 8 triệu và U bằng 0 cho phần này.

### 8.3. PAY-07 ngày 08/07

Khách trả 18.600.000 với phân bổ đã cho:

~~~text
Cho INV-10 = 12.600.000
Cho INV-20 = 6.000.000
Tổng PAY-07 = 18.600.000

INV-10 còn phải thu = 12.600.000 – 12.600.000 = 0
INV-20 còn phải thu = 8.000.000 – 6.000.000 = 2.000.000
~~~

Bút toán logic:

~~~text
Nợ Tiền/ngân hàng                       18.600.000
    Có Phải thu INV-10                  12.600.000
    Có Phải thu INV-20                   6.000.000
~~~

Payment không làm phát sinh thêm doanh thu. Không chuyển 18,6 triệu thành doanh thu tháng 7 chỉ vì tiền đến trong tháng 7.

Dữ kiện cho biết INV-10 được trả hết và 6 triệu của INV-20 được thanh toán. Khi kiểm tra SAP, phải xem cơ chế partial payment/residual item và clearing thực sự được sử dụng. Một số phương pháp giữ invoice và partial payment còn open; phương pháp residual item có thể clear invoice gốc và tạo item phần còn lại. [SAP Help – Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US)

Vì vậy, **2 triệu còn phải thu kinh tế** không bắt buộc phải nằm trên đúng một FI line có amount 2 triệu. Ghi khóa các item và phép cộng thuần để chứng minh phần còn lại.

### 8.4. Tranh chấp không tự giảm doanh thu

Từ 08/07 đến trước thỏa thuận 12/07, phần 2 triệu chưa trả đang tranh chấp. Theo quy ước ca:

- AC-07 vẫn có hiệu lực.
- Doanh thu WBS-20 vẫn 8 triệu.
- AR còn 2 triệu.
- Chưa có giảm giá được ký để giảm doanh thu.
- Không tự chuyển phần này về khoản chưa hóa đơn vì invoice đã có.

Không tạo CM-07 trước ngày ký chỉ để làm AR bằng số khách đồng ý trả ở thời điểm trao đổi. Nếu cần theo dõi dispute, dùng trạng thái/hồ sơ riêng; không thay đổi amount doanh thu khi chưa có sự kiện điều chỉnh theo dữ kiện.

### 8.5. CM-07 ngày 12/07

Hai bên duyệt giảm **500.000 cho INV-20**. Bút toán logic của ca:

~~~text
Nợ Giảm trừ doanh thu WBS-20               500.000
    Có Phải thu INV-20                    500.000
~~~

Đọc đúng chiều: giảm doanh thu thuần và giảm phải thu. Không ghi expense thêm 500.000 trong bảng lãi gộp, vì dữ kiện gọi đây là giảm giá được trừ doanh thu.

SAP định nghĩa credit memo là billing document làm giảm phải thu; vẫn phải kiểm tra reference, status FI và account thực tế, không coi một request là đã có tác động kế toán. [SAP Help – Credit Memo and Debit Memo](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/1670b6535fe6b74ce10000000a174cb4.html)

Sau CM-07:

~~~text
Doanh thu thuần WBS-20 = 8.000.000 – 500.000 = 7.500.000
AR INV-20 còn lại = 8.000.000 – 6.000.000 – 500.000
                  = 1.500.000
~~~

1,5 triệu còn lại vẫn phải thu. Không tự write-off, không chuyển thành giảm doanh thu thêm và không coi dự án đã hết công nợ.

### 8.6. Bảng chuyển động tháng 7

Đơn vị: triệu đồng. U là khoản đã nghiệm thu chưa lập hóa đơn trong mô hình ca.

| Sự kiện | Doanh thu kỳ | Hóa đơn thuần kỳ | Thu tiền | Tăng/giảm U | Tăng/giảm AR |
|---|---:|---:|---:|---:|---:|
| INV-10 ngày 02/07 | 0 | +12,6 | 0 | −12,6 | +12,6 |
| TS-20R ngày 04/07 | 0 | 0 | 0 | 0 | 0 |
| AC-07 ngày 05/07 | +8 | 0 | 0 | +8 | 0 |
| INV-20 ngày 05/07 | 0 | +8 | 0 | −8 | +8 |
| PAY-07 ngày 08/07 | 0 | 0 | +18,6 | 0 | −18,6 |
| CM-07 ngày 12/07 | −0,5 | −0,5 | 0 | 0 | −0,5 |
| Tổng biến động tháng 7 | +7,5 | +20,1 | +18,6 | −12,6 | +1,5 |

U đầu tháng 7 là 12,6 nên cuối tháng bằng 0. AR đầu tháng bằng 0 nên cuối tháng 1,5. TS-20R không có amount vì nó thay trạng thái duyệt của giờ cũ, không thêm giao dịch kinh tế theo dữ kiện.

Nếu mô phỏng dùng một dòng nghiệp vụ AC-07/INV-20 hợp nhất cùng ngày, kết quả tổng giống nhau. Không đồng thời cộng dòng hợp nhất và hai dòng chi tiết.

## 9. Đối chiếu tháng, vòng đời và WBS

### 9.1. Bảng kết quả theo kỳ

Đơn vị: triệu đồng. Doanh thu và hóa đơn thuần đã trừ giảm giá đúng tháng 7.

| Kỳ | Doanh thu | Hóa đơn thuần | Thu tiền | Chi phí | Lãi gộp | AR cuối kỳ | Đã nghiệm thu chưa hóa đơn cuối kỳ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tháng 6 | 12,6 | 0 | 0 | 9 | 3,6 | 0 | 12,6 |
| Tháng 7 | 7,5 | 20,1 | 18,6 | 0 | 7,5 | 1,5 | 0 |
| Cả dự án | 20,1 | 20,1 | 18,6 | 9 | 11,1 | 1,5 | 0 |

Tháng 7 không có chi phí mới theo dữ kiện. Chi phí của 8 giờ WBS-20 và khoản 400 nghìn đã ở tháng 6. Lãi gộp tháng 7 bằng 7,5 triệu không có nghĩa làm dịch vụ không có chi phí; đó là hệ quả phân kỳ chi phí trước và nghiệm thu sau trong ca.

### 9.2. Đối chiếu số dư U

Trong phạm vi DV-07, không có ứng trước, deferral, foreign currency hoặc điều chỉnh khác:

~~~text
U cuối kỳ
  = U đầu kỳ
    + Doanh thu thuần trong kỳ
    – Hóa đơn thuần trong kỳ

Tháng 6:
  0 + 12,6 – 0 = 12,6

Tháng 7:
  12,6 + 7,5 – 20,1 = 0
~~~

CM-07 giảm cả doanh thu thuần và hóa đơn thuần 0,5 nên không làm U tăng hoặc giảm trong ca. Không lấy doanh thu gross 8 trừ hóa đơn net 20,1; phải dùng cùng cơ sở.

Công thức này là đẳng thức kiểm chứng của bộ dữ kiện đơn giản. Không áp cho mọi hợp đồng có advance billing, contract liability, retainage, write-off hoặc thay đổi khác mà không bổ sung thành phần.

### 9.3. Đối chiếu AR

~~~text
AR cuối kỳ
  = AR đầu kỳ + Hóa đơn thuần – Thu tiền áp vào AR

Tháng 6:
  0 + 0 – 0 = 0

Tháng 7:
  0 + 20,1 – 18,6 = 1,5
~~~

Không lấy doanh thu tháng 7 7,5 trừ thu tiền 18,6 để kết luận AR âm 11,1. Tiền tháng 7 trả cả invoice của phần doanh thu tháng 6, nên phải dùng ledger AR và hóa đơn.

Không trừ CM-07 thêm lần nữa nếu đã dùng “hóa đơn thuần 20,1”. Nếu dùng hóa đơn gross 20,6 thì trừ riêng 0,5; chỉ chọn một cách.

### 9.4. Đối chiếu toàn vòng đời

~~~text
Doanh thu = 12,6 + 7,5 = 20,1
Hóa đơn thuần = 12,6 + 8 – 0,5 = 20,1
Thu tiền = 18,6
AR = 20,1 – 18,6 = 1,5
Chi phí = 9
Lãi gộp = 20,1 – 9 = 11,1
U cuối = 0
~~~

Các dòng doanh thu, hóa đơn, cash và cost là luồng phát sinh có thể tổng hợp theo kỳ trong phạm vi ca. AR và U là số dư tại thời điểm; dòng “Cả dự án” dùng số dư cuối cùng, không cộng 0 + 1,5 hoặc 12,6 + 0 như một phép tổng số dư qua tháng.

Một số dư tháng 6 bằng 12,6 và tháng 7 bằng 0 không có nghĩa cả dự án có U 12,6. Cuối vòng đời được xét ở tháng 7, U bằng 0.

### 9.5. Đối chiếu theo WBS

| WBS | Doanh thu thuần vòng đời | Chi phí | Lãi gộp | AR cuối theo phân bổ ca | U cuối |
|---|---:|---:|---:|---:|---:|
| WBS-10 | 12,6 | 5,4 | 7,2 | 0 | 0 |
| WBS-20 | 7,5 | 3,6 | 3,9 | 1,5 | 0 |
| PS-07 | 20,1 | 9 | 11,1 | 1,5 | 0 |

Không chuyển chi phí WBS-20 sang WBS-10 vì WBS-10 được nghiệm thu trước. Không phân bổ CM-07 cho cả hai WBS nếu giảm giá chỉ thuộc INV-20.

Nếu journal entry FI không có WBS trên customer line nhưng thông tin có thể truy qua invoice/item, dùng mapping được kiểm soát. Không suy phân bổ chỉ bằng tỷ lệ doanh thu khi đã có dữ kiện invoice và payment allocation rõ.

### 9.6. Bảng trạng thái không thay bảng số tiền

Một dòng “WBS-10 billed” chưa chứng minh doanh thu tháng 6 đã ghi đủ. Một dòng “WBS-20 completed” chưa chứng minh 1,5 triệu phải thu đã thu xong.

Giữ ít nhất các lớp: giờ/approval, nghiệm thu, recognition, billing, payment/clearing và data completeness. Trạng thái kỹ thuật dự án có thể đã hoàn tất trong một quy trình, nhưng khoản phải thu vẫn theo dõi độc lập.

## 10. Nhánh đối chứng Đủ/Lỗi: khác kỳ hay thiếu dữ liệu?

### 10.1. Phạm vi khóa của phép thử

Chỉ dùng **PS-07, WBS-10, năm 2026** và hai dòng nguồn:

| Khóa logic | Sự kiện | Timestamp nguồn | Posting date | Amount | Tác động doanh thu |
|---|---|---|---|---:|---:|
| PS-07/WBS-10/2026/REV-06/10 | Ghi nhận theo AC-06 | 30/06 17:00 | 30/06 | 12.600.000 | +12.600.000 tháng 6 |
| PS-07/WBS-10/2026/INV-10/10 | Chuyển U sang AR | 02/07 09:00 | 02/07 | 12.600.000 | 0 |

Mỗi lượt chốt dữ liệu lúc 18:00 theo giờ Việt Nam. Không đưa TS-20, AC-07, INV-20 hoặc CM-07 vào phép thử này. Các giao dịch đó thuộc báo cáo dự án chính, không thuộc kiểm tra hai khóa WBS-10.

Bản Đủ và bản Lỗi là hai bản sao độc lập của sổ dịch vụ. Không cộng doanh thu 12,6 của bản Đủ với 12,6 sau sửa của bản Lỗi thành 25,2.

### 10.2. Kết quả từng lượt phải giữ nguyên

| Bản sao | Lượt/ngày | Sự kiện xử lý | Dòng nguồn đọc | Dòng ghi mới | Doanh thu tháng 6 tại đích |
|---|---|---|---:|---:|---:|
| Đủ | OK-1, 30/06 | Nạp REV-06/10 | 1 | 1 | 12.600.000 |
| Đủ | OK-2, 02/07 | Nạp INV-10/10 | 1 | 1 | 12.600.000 |
| Lỗi | ERR-1, 30/06 | Dừng trước khi ghi REV-06/10 | 1 | 0 | 0 |
| Lỗi | ERR-2, 02/07 | Chỉ nạp INV-10/10 | 1 | 1 | 0 |
| Lỗi | FIX-1, 03/07 | Nạp bù REV-06/10 | 1 | 1 | 12.600.000 |
| Lỗi | FIX-2, 03/07 | Đọc lại cùng khóa sau FIX-1 | 1 | 0 | 12.600.000 |

“Dòng nguồn đọc 1” là delta của một lượt cho một source line, không phải tổng số key lũy kế. “Dòng ghi mới 0” ở ERR-1 khác ý nghĩa với FIX-2:

- ERR-1: chưa ghi vì lỗi trước bước write.
- FIX-2: không ghi mới vì cùng key đã được xử lý sau FIX-1; readback phải xác nhận record đúng.

Không coi hai số 0 này là cùng một trạng thái thành công/thất bại.

### 10.3. Bản Đủ chỉ có khác kỳ hợp lệ

Sau OK-1 tại 30/06 18:00:

- Nguồn có REV-06/10.
- Đích có cùng key và amount.
- Doanh thu tháng 6 tại đích là 12,6 triệu.
- Hóa đơn tháng 6 bằng 0.
- U tháng 6 theo mô hình là 12,6 triệu.

Sau OK-2 tại 02/07 18:00:

- Đích có thêm INV-10/10.
- Revenue tháng 6 vẫn 12,6 triệu.
- INV-10 có revenue impact bằng 0.
- Hóa đơn tháng 7 tăng 12,6; U chuyển sang AR.
- Không có doanh thu tháng 7 12,6 từ invoice này.

Việc tháng 6 không có hóa đơn là **khác kỳ giữa nghiệm thu và billing**, không phải lỗi nguồn thiếu doanh thu. Chứng minh bằng đủ hai khóa theo timeline, không chỉ bằng tổng tiền.

### 10.4. Bản Lỗi bị thiếu dòng recognition

Sau ERR-1, nguồn có REV-06/10 trước cutoff nhưng đích chưa ghi. Đây là thiếu dữ liệu đích, không phải sự kiện nghiệm thu chưa có.

Sau ERR-2, INV-10/10 đã vào nhưng doanh thu tháng 6 vẫn 0. Invoice đã về không tự tái tạo dòng recognition bị mất. Nếu chỉ kiểm tra “có INV-10” hoặc “hóa đơn tháng 6 bằng 0”, có thể bỏ sót lỗi.

| Phép kiểm tra | Bản Đủ sau OK-2 | Bản Lỗi sau ERR-2 |
|---|---|---|
| Hóa đơn tháng 6 | 0 | 0 |
| Có INV-10/10 tại đích | Có | Có |
| Có REV-06/10 tại đích | Có | Không |
| Doanh thu tháng 6 tại đích | 12,6 triệu | 0 |
| Revenue impact INV-10 | 0 | 0 |
| Kết luận | Khác kỳ, đủ dữ liệu | Thiếu recognition line |

Cả hai bản đều có invoice tháng 6 bằng 0, nhưng chỉ một bản có doanh thu tháng 6 đúng. Đây là lý do phải kiểm tra source-to-target key completeness và measure theo loại sự kiện.

### 10.5. Không biến invoice thành recognition để vá số

Một cách sửa sai là gán INV-10/10 revenue +12,6 vào tháng 6 hoặc tháng 7 để bù dòng thiếu. Nó làm sai loại sự kiện và có thể nhân đôi khi REV-06 được nạp bù.

Cách sửa theo đề là **FIX-1 nạp đúng REV-06/10** với posting date nguồn 30/06, giữ timestamp nạp thực tế 03/07. INV-10/10 vẫn có revenue impact 0.

Nếu ledger đích có kiểm soát chống số dư U âm, INV-only có thể bị cảnh báo/quarantine theo thiết kế. Nhưng trong phép thử đã cho, ERR-2 ghi mới 1 dòng; không được sửa dữ kiện thành “ERR-2 bị chặn và không ghi”. Bài ghi hiện trạng đã cho rồi kiểm tra thiếu key/imbalance theo mô hình.

### 10.6. Dấu hiệu bất thường nếu áp đầy đủ sổ logic

Trong mô hình U/AR ở trên, một dòng INV chuyển U sang AR mà thiếu dòng REV làm tăng U trước đó có thể khiến U riêng phạm vi bị âm. Đây là cảnh báo cần điều tra, không phải lý do dùng max(0, U) để giấu lỗi.

Tuy nhiên, chỉ tiêu được đề cho trực tiếp ở bản sao là doanh thu tháng 6 và số dòng. Khi kiểm tra một hệ thống đích thật, phải đọc các balance khác thực tế trước khi khẳng định amount U/AR đã posted. Không tự bịa chứng từ FI hoặc kết quả chặn ngoài dữ kiện.

### 10.7. FIX-1 sửa đủ key và đúng kỳ

Ngày 03/07:

1. Xác nhận logical key REV-06/10 chưa tồn tại ở bản Lỗi.
2. Đối chiếu payload với nguồn: PS-07, WBS-10, 2026, amount 12,6 triệu, posting date 30/06.
3. Nạp đúng một dòng.
4. Readback key và amount.
5. Tính lại doanh thu tháng 6 tại đích: 12,6 triệu.
6. Kiểm tra INV-10/10 vẫn revenue 0.
7. Ghi nhận load date/time 03/07 và run FIX-1 riêng với posting date.

Kết quả doanh thu tháng 6 sau sửa là một bản báo cáo tháng 6 được tái tính với dữ liệu bổ sung. Snapshot lỗi đã phát hành trước đó vẫn phải có dấu vết và ghi chú sửa; không đổi lịch sử log ERR-1 thành thành công.

### 10.8. FIX-2 chứng minh không ghi trùng

Sau FIX-1, FIX-2 đọc lại cùng logical key. Kết quả yêu cầu:

~~~text
Dòng nguồn đọc = 1
Dòng ghi mới = 0
Số bản ghi của REV-06/10 tại bản Lỗi = 1
Doanh thu tháng 6 = 12.600.000
~~~

Run ID FIX-1 và FIX-2 khác nhau không được dùng làm lý do chèn hai business records. Chống trùng dựa trên key nghiệp vụ của dòng trong namespace bản sao, không chỉ dựa trên run ID.

Không chỉ kiểm tra “ghi mới 0”: phải đọc record hiện hữu để bảo đảm amount/date/WBS đúng. Nếu cùng key nhưng payload khác, đó là xung đột cần quy trình cập nhật/phiên bản/đảo phù hợp, không được bỏ qua như duplicate lành mạnh.

### 10.9. Điều kiện chấp nhận trước khi phát hành

Đối với mỗi bản sau khi đã ở trạng thái đầy đủ:

- Có đúng một logical key REV-06/10.
- Có đúng một logical key INV-10/10.
- Hai key đúng PS-07/WBS-10/năm 2026.
- REV-06 revenue tháng 6 = 12.600.000.
- INV-10 revenue impact = 0.
- Invoice tháng 6 = 0.
- Invoice tháng 7 cho nhánh = 12.600.000.
- Không có WBS-20 lọt vào phép thử.
- Load timestamp, posting date và cutoff không bị thay thế lẫn nhau.
- Lượt đọc lại không làm tăng số bản ghi hoặc doanh thu.

Không dùng tổng row count 2 làm tiêu chí duy nhất. Hai dòng INV duplicate cũng có thể đủ count 2 nhưng thiếu REV. Phải kiểm tra tập key cụ thể và nội dung measure.

## 11. Tìm bằng chứng trong SAP theo đúng phạm vi triển khai

### 11.1. Ánh xạ đối tượng trước khi chọn app

PS-07/WBS-10/WBS-20 là cấu trúc nghiệp vụ của tình huống. Trong một triển khai, billing element, work package, sales order item và WBS có thể có quan hệ khác nhau. Không mặc định một WBS trong đề chính là billing element của F4374.

Lập bảng ánh xạ:

| Nhãn DV-07 | Mã hệ thống thật cần ghi | Quan hệ cần xác minh |
|---|---|---|
| HD-07/KH-07 | Contract/customer/payer | Đúng điều kiện và người thanh toán |
| PS-07 | Customer project/EPPM project | Đúng loại dự án và company code |
| WBS-10/WBS-20 | WBS/work package/billing element | Đúng đối tượng tập hợp cost và revenue |
| TS-10/TS-20/TS-20R | Time document/approval record | Dòng giờ gốc và thay đổi trạng thái |
| EX-07 | Expense/cost document | Chi hộ hay tự chịu, WBS và amount |
| AC-06/AC-07 | Acceptance evidence/workflow | Đúng scope, ngày và người xác nhận |
| REV-06/10 | Recognition source/journal mapping | Đúng kỳ, account, amount và event type |
| INV-10/INV-20 | Billing và journal entry | Đúng source, amount và recognition effect |
| PAY-07/CM-07 | Payment/credit memo/FI items | Đúng invoice allocation và số dư |

Nếu thiếu chức năng gốc cho một nhãn, ghi nơi lưu bằng chứng và phương pháp mô phỏng. Không tự tạo một transaction SAP không tồn tại hoặc gán tên chứng từ giả như chức năng chuẩn.

### 11.2. Manage Project Billing trả lời câu hỏi billing

Trong phạm vi Professional Services được hỗ trợ, Manage Project Billing, F4374, hỗ trợ theo dõi billing element, chuẩn bị project billing request và sinh billing document request. PBR là bước trung gian, có thể chứa phần to bill, postponed và written off; BDR chỉ chứa phần được đưa đi billing. [SAP Help – Manage Project Billing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/29cf986299714386847f4d4c9bb86994/09bddf5612e54600a06539c2e4250d30.html)

Do đó, cần tách:

~~~text
Giờ/expense phát sinh
→ Phần đủ điều kiện theo DV-07
→ PBR chuẩn bị nếu triển khai dùng
→ BDR
→ Billing document
→ FI và recognition/reclassification
~~~

“To Bill” trong app không tự bằng doanh thu theo nghiệm thu của ca. PBR submitted không tự bằng invoice đã posted. BDR không phải journal entry ghi nhận doanh thu.

SAP FAQ phân biệt PBR với BDR và mô tả các trạng thái lượng/value di chuyển giữa To Bill, Billing in Process và Billed theo bước xử lý. Đây là chỉ báo vận hành cần đối chiếu, không thay số liệu recognition. [SAP Help – Billing for Projects: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/29cf986299714386847f4d4c9bb86994/855903f8d7614ee092e6d998ff450325.html?locale=en-US)

Với DV-07, không dùng write-off trong billing preparation để thay sự kiện CM-07 ngày 12/07 nếu nó làm thay kỳ hoặc mất chuỗi INV-20. “Postpone billing” cũng không tự có nghĩa hoãn doanh thu; phải kiểm tra chính sách recognition riêng.

### 11.3. Xem recognition và các bút toán cấu thành

Event-Based Revenue Recognition – Projects có thể là điểm vào xem kết quả theo đối tượng nếu hệ thống dùng EBRR. Inspect Revenue Recognition Postings có thể hỗ trợ xem tác động vào balance sheet và income statement theo project/WBS, ledger và currency type trong phạm vi được cung cấp. [SAP Help – Inspect Revenue Recognition Postings, ví dụ Project-Based Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD_BEST_PRACTICES/416cccb9fd70f47c078b11fff6790d62/054a28e854b94f209d4c39ca7a3c153c.html?locale=en-US&state=PRODUCTION&version=2608)

Khi mở kết quả:

1. Chọn project/WBS đúng.
2. Chọn ledger/accounting principle và currency nhất quán.
3. Chọn kỳ và document range phù hợp.
4. Tìm recognition posting của AC-06/REV-06.
5. Tìm billing posting và adjustment của INV-10.
6. Đối chiếu cộng thuần doanh thu, U và AR.
7. Giữ journal entry keys để người khác truy lại.

Không cộng các ledger kế toán song song thành doanh thu kinh doanh gấp đôi. Không so company code currency với display currency mà bỏ qua tỷ giá.

### 11.4. Chạy lại recognition không phải cách sửa mọi lỗi thiếu dữ liệu

Run Revenue Recognition – Projects, F4277, có thể tính lại các WBS relevant và tạo adjustment khi giá trị khác các postings trước; có simulation trong phạm vi tài liệu. To Period xác định kỳ tính lại. [SAP Help – Run Revenue Recognition – Projects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/0b8b965739126d10e10000000a441470.html)

Phải phân biệt:

- **Lỗi calculation/configuration trong source:** có thể cần xử lý issue, revalue hoặc run phù hợp.
- **Source đã đúng, target thiếu REV-06 do nạp lỗi:** cần sửa pipeline/replication và nạp key thiếu.
- **Báo cáo chọn sai kỳ hoặc measure:** cần sửa bộ lọc/định nghĩa.
- **Nghiệm thu chưa có:** không có cơ sở tạo doanh thu chỉ bằng rerun.

Trong nhánh bản Lỗi của DV-07, nguồn REV-06 đã có đúng 30/06. Chạy lại recognition nguồn không phải lời giải mặc định; có nguy cơ tạo/điều chỉnh ngoài vấn đề thực sự nếu không cần. Phải kiểm tra dữ liệu nguồn trước.

### 11.5. Project Financial Booklet là điểm phân tích, vẫn cần drill-down

Project Financial Booklet – Professional Services hỗ trợ các góc nhìn dự án, billing element và giờ công cùng cost/revenue/margin trong phạm vi áp dụng. Khi dùng, kiểm tra page, measure, filter và technical information của báo cáo. [SAP Help – Project Financial Booklet – Professional Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6175604fc874bfe84aa14d2f9ae1fbd/912ede002fef4b31a6130596137c6069.html?locale=en-US)

Các measure recognized revenue, billed revenue và revenue adjustment có ý nghĩa khác nhau trong reporting model. Không chỉ đổi nhãn một measure thành “doanh thu theo nghiệm thu” nếu cấu hình/account mapping chưa phù hợp. Tài liệu key figures của booklet enterprise projects cũng tách các measure và semantic tag tương ứng; cần xem đúng app/model của hệ thống. [SAP Help – Key Figures for the Project Financial Booklet – Enterprise Projects App](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6175604fc874bfe84aa14d2f9ae1fbd/b3270f1f2c8f4156bcdc4765a2f9e3a1.html)

Nếu mô phỏng ngoài EBRR, ghi rõ báo cáo riêng dùng logic DV-07; không tuyên bố đó là output chuẩn của booklet.

### 11.6. AR và billing document flow

Từ billing, kiểm tra invoice/item, payer và FI documents. Từ FI/AR, kiểm tra payment allocation, partial/residual và credit memo. Đừng chỉ dùng cùng project code để gán mọi tiền thu cho mọi WBS.

Process flow trong billing có thể rút gọn theo vai trò; document flow hoặc các app khác có phạm vi hiển thị khác. Không thấy node trên sơ đồ hiện tại chưa chứng minh chứng từ không tồn tại. Kiểm tra trực tiếp theo số và quyền khi cần. [SAP Help – Functional Details: Manage Billing Documents – Version 2, Process Flow](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?q=pro+forma+invoice+)

## 12. Quy trình kiểm chứng cuối kỳ

### 12.1. Bước 1 — Khóa scope và phương pháp

Ghi rõ:

- DV-07, HD-07/KH-07, PS-07 và WBS thuộc phạm vi.
- Quy tắc nghiệm thu của ca, đơn giá và cost rule.
- Tháng/kỳ, timezone, cutoff và thời điểm trích xuất.
- Mô phỏng sổ logic hay hệ thống recognition thật.
- Mapping account/measure và cách tránh double count.
- Ledger, company code, currency khi dùng dữ liệu SAP.
- Bản sao hoặc môi trường nào đang được kiểm tra.

Không gộp baseline PS-07 với thử ngân sách, settlement về CC-20 hoặc SC-07. Những bản sao này có mục tiêu kiểm soát khác và không thuộc cost 9 triệu của baseline.

### 12.2. Bước 2 — Kiểm tra giờ gốc và approval history

Đối chiếu TS-10/TS-20 theo dòng và WBS. Tại 30/06, xác nhận 20 thực làm, 17 được duyệt, 3 trả hồ sơ. Kiểm tra TS-20R chỉ cập nhật đúng ba giờ gốc.

Giữ số giờ và trạng thái theo thời điểm. Không dùng trạng thái hiện tại 20 giờ đều được duyệt để ghi lại snapshot 30/06 thành 20 giờ duyệt khi thực tế lúc đó chỉ có 17.

Đề nghị thêm 2 giờ chưa duyệt và không nằm timesheet không được nhập vào phép tính cost/revenue. Kế hoạch BG-07 20 giờ không thay thế actual time.

### 12.3. Bước 3 — Kiểm tra chi hộ và chi phí tự chịu

EX-07 gồm hai khoản khác nhau:

- WBS-10: 600.000 được khách duyệt thu lại đúng giá.
- WBS-20: 400.000 nội bộ tự chịu.

Không gộp thành 1 triệu chi hộ được bill. Kiểm tra document line/WBS/reason để doanh thu và cost đúng thành phần.

Đối chiếu cost 9 triệu về đúng tháng 6, không vốn hóa và không thêm cost tháng 7 từ TS-20R.

### 12.4. Bước 4 — Kiểm tra nghiệm thu

Đọc AC-06 và AC-07, xác nhận quantity/value, WBS, ngày, bên ký và ngoại lệ. AC-06 chấp nhận WBS-10 cùng chi hộ, hoãn toàn WBS-20; AC-07 mới chấp nhận 8 giờ WBS-20 ngày 05/07.

Một email “đang triển khai tốt” không thay nghiệm thu nếu quy trình yêu cầu biên bản. Một trạng thái project Completed cũng không thay phạm vi AC.

Nếu thiếu dữ liệu nghiệm thu, ghi chưa đủ căn cứ. Không dùng việc invoice đã lập hoặc khách đã trả tiền để giả lập ngày nghiệm thu trước đó.

### 12.5. Bước 5 — Truy recognition posting

Từ AC-06, tìm REV-06/10 nguồn và các FI line liên quan. Xác nhận PS-07/WBS-10, amount 12,6 triệu, posting date 30/06 và timestamp 17:00 trong nhánh test.

Kiểm tra doanh thu tháng 6 và số dư U. Nếu chỉ có invoice tháng 7, tiếp tục tìm recognition source; không tự kết luận doanh thu tháng 6 bằng 0.

Nếu nguồn không có posting dù nghiệm thu có, đó là vấn đề cần xử lý ở source/recognition, khác lỗi target thiếu khi nguồn đã đúng.

### 12.6. Bước 6 — Truy billing và điều chỉnh chống ghi trùng

INV-10 phải chuyển 12,6 triệu U sang AR, revenue impact thuần 0. Kiểm tra cặp/tập postings đầy đủ theo phương pháp thật.

INV-20 phải phản ánh 8 giờ WBS-20, 8 triệu trước CM. Không có khoản 400 nghìn tự chịu trên invoice. Không tạo invoice khác cho chi hộ 600 nghìn sau khi đã nằm trong INV-10.

Nếu có PBR/BDR, kiểm tra chúng như các bước trung gian và không cộng amount request thêm vào billed/recognized revenue.

### 12.7. Bước 7 — Truy payment và giảm giá

Đối chiếu PAY-07 18,6 triệu được chia đúng 12,6 cho INV-10 và 6 cho INV-20. Tính AR trước CM là 2 triệu.

Đối chiếu thỏa thuận 12/07 và CM-07 500 nghìn cho INV-20. Tính AR sau CM 1,5 triệu, doanh thu thuần WBS-20 7,5 triệu. Không giảm thêm 1,5 triệu vì tranh chấp còn lại.

Giữ account, amount, currency, posting date và clearing relation thực tế. “Đã trả hết INV-10” theo dữ kiện phải được map tới FI items trong cách triển khai, không suy từ một amount tổng payer.

### 12.8. Bước 8 — Kiểm tra nguồn–đích và replay

Cho hai bản sao, kiểm tra key set, số nguồn đọc, số ghi mới và readback. Nguồn REV/INV có vai trò khác nhau; replay cùng key không tạo mới.

Nếu cùng key nhưng amount hoặc posting date khác, ghi conflict; không tự bỏ qua vì key đã có. Nếu lỗi sau khi ghi nhưng trước ACK, phải đọc đích trước retry. Điều này giúp tránh một lần timeout trở thành hai lần doanh thu.

Không dùng một checksum/tổng amount duy nhất thay kiểm tra key: +12,6 của REV bị thiếu và +12,6 invoice bị gán nhầm revenue có thể làm tổng giống nhau nhưng sai kỳ/loại.

### 12.9. Bước 9 — Đối chiếu các phương trình

Thực hiện ba chiều:

~~~text
Revenue – cost = gross margin
U đầu + recognized revenue net – invoices net = U cuối
AR đầu + invoices net – allocated cash = AR cuối
~~~

Chỉ áp các phương trình trong phạm vi các giả định DV-07. Khi có nhiều currency, deferral, write-off hoặc advance, cần thêm các thành phần tương ứng.

Đối chiếu cả theo tháng, WBS và toàn project. Một tổng dự án đúng có thể che gán nhầm giữa WBS-10/WBS-20 hoặc ghi nhầm tháng.

### 12.10. Bước 10 — Chốt báo cáo và giữ ngoại lệ

Báo cáo cần nêu:

- Những kết luận có evidence.
- Số liệu missing/conflict và owner.
- Dữ liệu đã được nạp sau cutoff và phiên bản restatement.
- Phương pháp mô phỏng hoặc recognition thật.
- Khoản chưa hóa đơn và AR còn mở với tuổi/mốc theo dõi.
- Các việc không thuộc scope đang được theo dõi riêng.

Không phát hành bản Lỗi sau ERR-2 như bản đầy đủ chỉ vì invoice đã vào. Sau FIX-1/FIX-2, ghi bản sửa có dấu vết, không xóa lịch sử thất bại.

## 13. Ngoại lệ và tiêu chí đóng

| Ngoại lệ | Dấu hiệu | Owner cần phối hợp | Bằng chứng đóng |
|---|---|---|---|
| Giờ duyệt khác nghiệm thu | 17 giờ duyệt nhưng chỉ 12 nghiệm thu tháng 6 | Project manager và billing | Scope AC đúng và recognition đúng |
| TS-20R bị tính như giờ mới | Cost/actual hours tăng tháng 7 | Time owner và controlling | Mapping về 3 giờ cũ, không duplicate |
| Chi phí tự chịu bị bill | INV-20 có thêm 400.000 | Billing/project controller | Billing đúng 8 triệu và chuỗi sửa phù hợp |
| Recognition thiếu ở source | Có AC, chưa có bút toán đúng | FI/revenue recognition owner | Posting và account/period đúng |
| Target thiếu REV | Source có REV, target không có key | Data/integration owner | FIX-1 readback và reconciliation |
| Invoice bị cộng thêm revenue | INV-10 impact revenue khác 0 | FI và reporting owner | Mapping/adjustment đúng, revenue lũy kế không trùng |
| U không chuyển hết | INV-10 đã có nhưng U WBS-10 còn | FI/recognition owner | Đối chiếu U→AR đúng 12,6 triệu |
| Discount sai kỳ/WBS | CM-07 vào tháng 6 hoặc WBS-10 | Billing/FI | Tháng 7, INV-20/WBS-20 đúng |
| Replay tạo trùng | FIX-2 ghi thêm 1 dòng | Data owner | Key duy nhất, new rows 0 và amount đúng |
| AR bị xóa vì tranh chấp | 1,5 triệu biến mất không có chứng từ | AR/project owner | AR vẫn 1,5 hoặc có quyết định/chứng từ mới hợp lệ |

Một nhiệm vụ có thể hoàn tất recognition và billing nhưng AR vẫn mở. Đóng phần dữ liệu không có nghĩa khách đã trả hết; không dùng trạng thái kỹ thuật dự án để tự xóa nghĩa vụ 1,5 triệu.

## 14. Bài tập theo DV-07

Các bài dưới đây dùng đúng dữ liệu DV-07 ở các phần trước. Không cộng bản sao Đủ và Lỗi, không đưa biến thể ngân sách/settlement/SC-07 vào kết quả. Hãy giải trước khi xem phần tự đối chiếu.

### Bài 1 — Căn cứ ghi nhận cuối tháng 6

Dùng TS-10, TS-20, EX-07 và AC-06.

Yêu cầu:

1. Nêu ba số giờ thực làm, được duyệt và được nghiệm thu đến 30/06.
2. Tính doanh thu công, chi hộ thu lại và tổng doanh thu tháng 6.
3. Giải thích vì sao 5 giờ WBS-20 đã được duyệt chưa có doanh thu tháng 6.
4. Tính chi phí từng WBS và toàn dự án.
5. Nêu số phải thu và khoản đã nghiệm thu chưa hóa đơn cuối tháng.

### Bài 2 — INV-10 không tạo thêm doanh thu

Dùng REV-06/10 và INV-10/10.

Yêu cầu:

1. Viết bút toán logic của hai sự kiện.
2. Tính doanh thu lũy kế WBS-10 trước và sau INV-10.
3. Tính U và AR sau invoice, trước PAY-07.
4. Nếu billing chuẩn tạo Có doanh thu 12,6 triệu, điều gì còn phải được kiểm tra để đạt quy ước DV-07?
5. Nêu hai khóa logic và giải thích vì sao không loại một dòng chỉ vì amount bằng nhau.

### Bài 3 — TS-20R, AC-07 và chi phí đúng kỳ

Ngày 04/07 có TS-20R; ngày 05/07 có AC-07/INV-20.

Yêu cầu:

1. Sau TS-20R, tổng giờ thực làm WBS-20 có tăng không?
2. Có thêm chi phí 1.200.000 trong tháng 7 không?
3. Ngày 04/07 đã có doanh thu WBS-20 theo ca chưa?
4. Giá trị AC-07/INV-20 trước CM-07 là bao nhiêu?
5. Vì sao không cộng 400.000 chi phí nội bộ tự chịu vào invoice?
6. Khoản chưa hóa đơn WBS-20 cuối ngày 05/07 là bao nhiêu trong mô hình ca?

### Bài 4 — Thanh toán, tranh chấp và giảm giá

Dùng PAY-07 và CM-07.

Yêu cầu:

1. Phân bổ 18,6 triệu theo hai invoice.
2. Tính AR sau PAY-07 nhưng trước CM-07.
3. Tại giai đoạn tranh chấp trước 12/07, có giảm doanh thu WBS-20 xuống 6 triệu không?
4. Tính AR và doanh thu thuần WBS-20 sau CM-07.
5. Có được tự write-off khoản 1,5 triệu còn lại không?
6. Vì sao số dư AR kinh tế không bắt buộc phải nằm trên đúng một open item có cùng amount?

### Bài 5 — Bản Đủ và bản Lỗi sau 02/07

Tại mỗi bản sao sau lượt ngày 02/07, hóa đơn tháng 6 đều bằng 0 và INV-10/10 đã có tại đích. Bản Đủ có REV-06/10, bản Lỗi chưa có.

Yêu cầu:

1. Kết luận đúng của từng bản là gì?
2. Tại sao kiểm tra hóa đơn tháng 6 bằng 0 không đủ?
3. Revenue impact của INV-10/10 phải là bao nhiêu?
4. Có được gán doanh thu +12,6 cho INV-10 để bù REV bị thiếu không?
5. Nêu phép kiểm tra tập key và amount trước phát hành.
6. Có được thêm AC-07/WBS-20 vào đây để làm tổng project đúng không?

### Bài 6 — FIX-1 và FIX-2

Dùng đúng các lượt sửa ngày 03/07.

Yêu cầu:

1. FIX-1 đọc bao nhiêu dòng và ghi mới bao nhiêu?
2. Posting date của REV-06/10 sau nạp bù là ngày nào? Load date thuộc ngày nào?
3. FIX-2 đọc và ghi mới bao nhiêu?
4. Nếu FIX-2 ghi thêm một REV vì run ID khác, doanh thu tháng 6 sẽ sai thế nào trong trường hợp amount được cộng lại?
5. Nếu FIX-2 ghi mới 0 nhưng record hiện hữu có WBS hoặc amount sai, có đạt không?
6. Snapshot lỗi 30/06 có được xóa hoặc đổi log thành thành công sau FIX không?

### Bài 7 — Bảng hai kỳ và số dư

Tự lập lại bảng kết quả tháng 6, tháng 7 và toàn dự án cho các cột: doanh thu, hóa đơn thuần, thu tiền, chi phí, lãi gộp, AR và U cuối kỳ.

Sau đó:

1. Đối chiếu U tháng 7 bằng U đầu + revenue net − invoice net.
2. Đối chiếu AR tháng 7.
3. Tính doanh thu/cost/margin từng WBS cả vòng đời.
4. Giải thích vì sao không cộng U cuối tháng 6 và U cuối tháng 7 thành U cả dự án.
5. Nêu ba lỗi có thể làm tổng project trông đúng nhưng sai WBS hoặc sai kỳ.

## 15. Hướng dẫn tự đối chiếu

### Đáp án bài 1

| Chỉ tiêu đến 30/06 | WBS-10 | WBS-20 | PS-07 |
|---|---:|---:|---:|
| Giờ thực làm | 12 | 8 | 20 |
| Giờ duyệt | 12 | 5 | 17 |
| Giờ nghiệm thu | 12 | 0 | 12 |

~~~text
Doanh thu công = 12 × 1.000.000 = 12.000.000
Chi hộ được nghiệm thu = 600.000
Doanh thu tháng 6 = 12.600.000

Cost WBS-10 = 12 × 400.000 + 600.000 = 5.400.000
Cost WBS-20 = 8 × 400.000 + 400.000 = 3.600.000
Cost PS-07 = 9.000.000
~~~

AC-06 hoãn toàn bộ WBS-20, nên 5 giờ duyệt nội bộ chưa đạt gate nghiệm thu. 3 giờ trả hồ sơ vẫn là giờ thực làm và nằm trong cost.

AR cuối tháng 6 là 0; U là 12,6 triệu; lãi gộp 3,6 triệu.

### Đáp án bài 2

~~~text
REV-06/10, posting 30/06:
Nợ U             12.600.000
    Có Revenue   12.600.000

INV-10/10, posting 02/07:
Nợ AR            12.600.000
    Có U         12.600.000
~~~

Doanh thu lũy kế WBS-10 vẫn 12,6 triệu sau invoice. U từ 12,6 về 0; AR từ 0 lên 12,6 trước payment.

Nếu billing chuẩn có Có revenue, cần đọc cơ chế recognition/reclassification hoặc điều chỉnh mô phỏng được duyệt để kết quả revenue thuần của INV-10 bằng 0 và U giảm đúng. Không chỉ nhìn một line invoice rồi cộng thêm vào revenue.

Hai key:

~~~text
PS-07 / WBS-10 / 2026 / REV-06 / 10
PS-07 / WBS-10 / 2026 / INV-10 / 10
~~~

Chúng khác chứng từ và khác loại sự kiện. Amount bằng nhau là điều kiện đối chiếu chuyển số dư, không phải duplicate key.

### Đáp án bài 3

TS-20R không thêm giờ thực làm: WBS-20 vẫn 8 giờ, total PS-07 vẫn 20 giờ. Không có cost thêm 1,2 triệu tháng 7; cost của ba giờ đã nằm trong TS-20 tháng 6.

Ngày 04/07 chưa có doanh thu WBS-20 theo quy ước; AC-07 là 05/07. Giá trị trước CM là 8 × 1 triệu = 8 triệu. Khoản 400 nghìn nội bộ tự chịu không được bill.

AC-07 làm U tăng 8 triệu, INV-20 cùng ngày làm U giảm 8 triệu, nên cuối ngày 05/07 U của phần WBS-20 bằng 0. Doanh thu chỉ 8 triệu, không phải 16 triệu.

### Đáp án bài 4

~~~text
PAY-07:
  INV-10: 12.600.000
  INV-20: 6.000.000

AR trước CM = 8.000.000 – 6.000.000 = 2.000.000

Sau CM:
  AR = 2.000.000 – 500.000 = 1.500.000
  Revenue net WBS-20 = 8.000.000 – 500.000 = 7.500.000
~~~

Tranh chấp trước 12/07 không tự giảm doanh thu còn 6 triệu, vì AC-07 chưa bị đảo và chưa có thỏa thuận giảm theo dữ kiện. Khoản 1,5 triệu còn lại vẫn là phải thu, không tự write-off.

Partial payment và residual item có cách biểu diễn open/cleared items khác nhau. Phải đọc FI keys và tổng các item liên quan, không yêu cầu đúng một dòng 1,5 triệu nếu phương pháp hệ thống không biểu diễn như vậy.

### Đáp án bài 5

Bản Đủ có khác kỳ hợp lệ: recognition tháng 6 12,6 triệu, billing tháng 7 12,6 triệu. Bản Lỗi thiếu recognition line ở target, dù invoice đã nạp.

Invoice tháng 6 bằng 0 đúng cho cả hai, nên không đủ để kết luận completeness. Phải kiểm tra REV key, amount/period và INV key có revenue impact 0.

Không gán +12,6 revenue cho INV để vá lỗi. Khi REV được FIX, cách đó có thể nhân doanh thu thành 25,2 triệu hoặc làm sai kỳ/nguồn.

Cần đúng một REV-06/10 và một INV-10/10 trong namespace từng bản sao; đúng PS-07/WBS-10/2026, đúng amount 12,6, đúng dates và measure. Không đưa WBS-20 vào phép thử để bù lỗi.

### Đáp án bài 6

| Lượt | Dòng nguồn đọc | Dòng ghi mới | Revenue tháng 6 sau lượt |
|---|---:|---:|---:|
| FIX-1 | 1 | 1 | 12.600.000 |
| FIX-2 | 1 | 0 | 12.600.000 |

Posting date nguồn của REV vẫn 30/06; load date thực tế là 03/07. Nạp lại báo cáo/replica không có nghĩa tạo một posting mới tháng 7. Nếu thực tế cần sửa journal entry ERP trong kỳ đã khóa, đó là quy trình FI riêng cần quyết định; không dùng quyền sửa bản sao để giả định được backdate kế toán.

Nếu FIX-2 ghi duplicate và amount cộng lại, revenue tháng 6 sai thành 25,2 triệu. Run ID khác không làm key nghiệp vụ khác.

Ghi mới 0 vẫn không đạt nếu record cũ sai nội dung. Cần xử lý conflict với dấu vết, rồi readback đúng. Không xóa snapshot hoặc log lỗi cũ; phát hành bản điều chỉnh với ngày nạp bù và kết quả.

### Đáp án bài 7

Đơn vị triệu đồng:

| Kỳ | Revenue | Invoice net | Cash | Cost | Margin | AR cuối | U cuối |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tháng 6 | 12,6 | 0 | 0 | 9 | 3,6 | 0 | 12,6 |
| Tháng 7 | 7,5 | 20,1 | 18,6 | 0 | 7,5 | 1,5 | 0 |
| Toàn dự án | 20,1 | 20,1 | 18,6 | 9 | 11,1 | 1,5 | 0 |

~~~text
U tháng 7 = 12,6 + 7,5 – 20,1 = 0
AR tháng 7 = 0 + 20,1 – 18,6 = 1,5

WBS-10: revenue 12,6 – cost 5,4 = margin 7,2
WBS-20: revenue 7,5 – cost 3,6 = margin 3,9
Total: revenue 20,1 – cost 9 = margin 11,1
~~~

U là số dư tại thời điểm, không cộng qua kỳ. Cuối dự án trong phạm vi này là 0, không phải 12,6.

Ví dụ lỗi che lẫn:

- Dời REV-06 12,6 triệu sang tháng 7 làm tổng vòng đời có thể vẫn đúng nhưng tháng 6/7 sai.
- Gán CM-07 vào WBS-10 làm total revenue vẫn 20,1 nhưng WBS margin sai.
- Ghi cost WBS-20 3,6 triệu sang tháng 7 làm cost toàn dự án vẫn 9 nhưng lãi gộp kỳ sai.
- Gán invoice thành revenue và bỏ REV để tổng hiện tại giống nhau nhưng mất trace và period.
- Đọc cả hai bản sao làm total bị nhân đôi.

## 16. Hồ sơ kiểm chứng và báo cáo có thể phát hành

### 16.1. Mẫu sổ sự kiện DV-07

~~~text
BẢN SAO / ENVIRONMENT:
SYSTEM / CLIENT / COMPANY CODE:
PROJECT / WBS / YEAR:
SOURCE DOCUMENT / LINE:
EVENT TYPE:
SOURCE TIMESTAMP / TIMEZONE:
POSTING DATE / FISCAL PERIOD:
LOAD TIMESTAMP / RUN ID:
BUSINESS KEY / IDEMPOTENCY RESULT:

RELATED TIME / EXPENSE:
APPROVAL AT CUTOFF:
ACCEPTANCE / SCOPE / DATE:
BILLING REFERENCE:
AMOUNT / CURRENCY:
REVENUE IMPACT:
INVOICE IMPACT:
U MOVEMENT:
AR MOVEMENT:
COST IMPACT:
PAYMENT / CREDIT NOTE RELATION:

SAP JOURNAL KEY(S) / LINE MAPPING:
ACCOUNT / LEDGER / ASSIGNMENT:
READBACK KEY / AMOUNT / PERIOD:
EXCEPTION / OWNER:
SNAPSHOT VERSION / RESTATEMENT NOTE:
~~~

Mỗi sự kiện có measure riêng. Không dùng một cột “amount” rồi tổng tất cả time, recognition, invoice và cash thành revenue.

Ở bản sao dữ liệu, “dòng ghi mới” là kết quả ghi logical event. Không dùng số FI debit/credit lines làm thay số này; một sự kiện có thể có nhiều accounting lines.

### 16.2. Mẫu bridge cuối kỳ

| Nhóm | Đầu kỳ | Tăng trong kỳ | Giảm trong kỳ | Cuối kỳ | Evidence |
|---|---:|---:|---:|---:|---|
| U | … | Nghiệm thu/recognition | Chuyển sang invoice, điều chỉnh phù hợp | … | AC, REV, INV và postings |
| AR | … | Invoice và tăng nghĩa vụ nếu có | Payment, CM theo dữ kiện | … | Billing/FI, PAY, CM |
| Revenue kỳ | Không dùng số dư đầu | Recognition | Giảm giá/điều chỉnh đúng kỳ | Phát sinh thuần | Recognition và revenue adjustment |
| Cost kỳ | Không dùng số dư đầu | Thực làm/expense | Điều chỉnh hợp lệ nếu có | Phát sinh thuần | Time/cost postings |

Trong baseline DV-07 không có điều chỉnh cost khác. Cột “điều chỉnh phù hợp” là vị trí kiểm tra khi thực tế có dữ kiện mới, không cho phép tự tạo khoản để bridge cân.

### 16.3. Bằng chứng đóng từng lớp

| Lớp | Điều kiện đạt |
|---|---|
| Giờ và cost | 20 giờ thực làm; cost tháng 6 9 triệu; TS-20R không duplicate |
| Nghiệm thu | AC-06 đúng WBS-10/12 giờ/600 nghìn; AC-07 đúng 8 giờ WBS-20 |
| Recognition | Tháng 6 12,6; tháng 7 7,5 sau CM; đúng period/WBS |
| Billing | INV-10 12,6; INV-20 8; CM-07 −0,5; invoice net 20,1 |
| U | Tháng 6 cuối 12,6; tháng 7 cuối 0; chuyển U→AR không thêm revenue |
| AR/cash | PAY-07 18,6 theo phân bổ; AR cuối 1,5 còn mở |
| Data completeness | Hai key WBS-10 đầy đủ sau sửa; revenue impact của INV-10/10 bằng 0; replay không ghi mới |
| Lịch sử | Cutoff, source/load dates và bản sửa được giữ |
| Scope | Không cộng bản sao hoặc biến thể khác vào baseline |

Số liệu đúng phải đi cùng quan hệ và thời điểm đúng. Một total đúng do hai lỗi triệt tiêu không đạt.

### 16.4. Cách viết kết luận ngắn

**Báo cáo tháng 6 đầy đủ:**

> PS-07 ghi doanh thu tháng 6 là 12.600.000 theo AC-06/REV-06 cho WBS-10, chi phí 9.000.000 và lãi gộp 3.600.000. Chưa có hóa đơn hoặc AR tại cutoff; khoản đã nghiệm thu chưa lập hóa đơn là 12.600.000. Toàn bộ WBS-20 chưa nghiệm thu, dù 5 giờ đã duyệt.

**Báo cáo chuyển kỳ sau INV-10:**

> INV-10 ngày 02/07 chuyển 12.600.000 từ khoản chưa hóa đơn sang AR; tác động revenue của sự kiện bằng 0. Doanh thu tháng 6 của WBS-10 vẫn 12.600.000, không ghi thêm cùng khoản vào tháng 7.

**Báo cáo bản Lỗi sau ERR-2:**

> Target đã có INV-10/10 nhưng thiếu REV-06/10 dù source có bút toán trước cutoff 30/06. Revenue tháng 6 tại target đang thiếu 12.600.000. Đây là lỗi thiếu dòng dữ liệu, không chỉ khác kỳ invoice. Cần nạp key REV đúng và đọc lại revenue impact của INV-10/10 bằng 0.

**Báo cáo sau FIX-1/FIX-2:**

> Bản Lỗi đã nạp bù REV-06/10 với posting date 30/06, load date 03/07; revenue tháng 6 được tái tính 12.600.000. Replay cùng key không ghi mới; hai key WBS-10 đều đúng. Snapshot/log lỗi cũ được giữ và bản sửa có dấu vết.

**Báo cáo cuối tháng 7:**

> PS-07 có revenue và invoice net 20.100.000, cash 18.600.000, cost 9.000.000 và margin 11.100.000 cho cả dự án. U cuối kỳ bằng 0; AR còn 1.500.000 thuộc INV-20 sau CM-07. Khoản còn tranh chấp tiếp tục theo dõi, không tự write-off hoặc coi đã thu xong.

Kết luận đáng tin cậy phải truy được từ dòng công việc đến nghiệm thu, từ nghiệm thu đến recognition, rồi từ invoice đến AR và báo cáo đích. Khi invoice khác kỳ hoặc dữ liệu thiếu, dùng đầy đủ key, loại sự kiện và thời điểm để giải thích; không làm các số bằng nhau bằng cách ghi thêm revenue hoặc bỏ dòng nguồn.
